#!/usr/bin/env python3
"""
auto_pi_review.py - Auto pi instance review task.

Iteratively creates pi instances to review ygo_card_scoring_framework.md
in 100-line chunks, checking that all spec features are implemented in scorer/ code.

Logic:
  1. Start x=1. Each iteration reads lines x ~ x+100.
  2. Spawn a pi RPC instance, send the review task.
  3. If pi reports no issues -> x += 100, continue.
  4. If pi finds and fixes issues -> re-review same chunk.
  5. Max x = 16900.

State persisted in auto_review_state.json for resume support.
"""

import subprocess
import json
import sys
import os
import time
import shutil
from datetime import datetime

# ============ Configuration ============
FRAMEWORK_FILE = "ygo_card_scoring_framework.md"
MAX_X = 16900
STEP = 100
STATE_FILE = "auto_review_state.json"
LOG_FILE = "auto_review.log"
PI_MODEL = "deepseek-v4-flash"  # Model for pi instances
# =======================================


def log(msg: str):
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{timestamp}] {msg}"
    try:
        print(line)
    except UnicodeEncodeError:
        print(line.encode("ascii", errors="replace").decode("ascii"))
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def load_state() -> dict:
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"current_x": 1, "total_iterations": 0, "total_fixes": 0, "history": []}


def save_state(state: dict):
    """Atomic save to prevent corruption on Ctrl+C."""
    tmp = STATE_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
    os.replace(tmp, STATE_FILE)  # atomic on Windows/Linux


def check_git_clean() -> bool:
    """Check if working tree has uncommitted changes."""
    result = subprocess.run(
        ["git", "diff", "--stat"], capture_output=True, text=True,
        encoding="utf-8", errors="replace", cwd=os.getcwd()
    )
    return result.stdout.strip() == ""


def git_has_changes() -> bool:
    """Check if scorer/ code has changes."""
    result = subprocess.run(
        ["git", "status", "--porcelain", "scorer/"], capture_output=True, text=True,
        encoding="utf-8", errors="replace", cwd=os.getcwd()
    )
    return bool(result.stdout.strip())


def commit_changes(x: int, iteration: int) -> bool:
    """Commit scorer/ changes. Returns True on success."""
    # Remove stale lock file if present
    lock_file = os.path.join(os.getcwd(), ".git", "index.lock")
    if os.path.exists(lock_file):
        log("  [COMMIT] Removing stale .git/index.lock")
        try:
            os.remove(lock_file)
        except Exception as e:
            log(f"  [COMMIT] Cannot remove lock: {e}")
            return False

    # Remove Windows reserved-name files that break git
    for bad_name in ["nul", "NUL", "con", "CON", "prn", "PRN"]:
        for root, dirs, files in os.walk("scorer"):
            for f in files:
                if f.lower() == bad_name.lower():
                    bad_path = os.path.join(root, f)
                    log(f"  [COMMIT] Removing reserved-name file: {bad_path}")
                    try:
                        os.remove(bad_path)
                    except Exception:
                        pass

    add_result = subprocess.run(
        ["git", "add", "scorer/"], capture_output=True, text=True,
        encoding="utf-8", errors="replace", cwd=os.getcwd()
    )
    if add_result.returncode != 0:
        log(f"  [COMMIT] git add failed (rc={add_result.returncode}): {add_result.stderr.strip()[:200]}")
        return False

    staged = subprocess.run(
        ["git", "diff", "--cached", "--name-only"], capture_output=True, text=True,
        encoding="utf-8", errors="replace", cwd=os.getcwd()
    )
    staged_files = [l.strip() for l in staged.stdout.strip().split("\n") if l.strip()]
    log(f"  [COMMIT] Staged: {staged_files}")
    
    if not staged_files:
        log("  [COMMIT] Nothing staged, skipping.")
        return False

    msg = f"fix: spec alignment for lines {x}-{x + STEP} (iteration {iteration})"
    result = subprocess.run(
        ["git", "commit", "-m", msg], capture_output=True, text=True,
        encoding="utf-8", errors="replace", cwd=os.getcwd()
    )
    if result.returncode == 0:
        log(f"  [COMMIT] OK: {msg}")
        return True
    else:
        log(f"  [COMMIT] Failed (rc={result.returncode}): {result.stdout.strip()[:300]} | {result.stderr.strip()[:300]}")
        return False


def read_framework_lines(x: int) -> tuple:
    """Read lines x to x+STEP from framework file."""
    with open(FRAMEWORK_FILE, "r", encoding="utf-8") as f:
        lines = f.readlines()
    start = max(0, x - 1)
    end = min(len(lines), x - 1 + STEP)
    chunk = "".join(lines[start:end])
    return chunk, start + 1, end


def build_task_prompt(x: int, chunk: str) -> str:
    """Build the task prompt for the pi instance."""
    preview = chunk[:500]
    prompt = f"""Quick spec-code alignment check:

Read ygo_card_scoring_framework.md lines {x} to {x + STEP}. The chunk begins:
```
{preview}
```

For each spec item in this chunk, verify it exists in scorer/ Python code.
Focus on: enum values, data class fields, function signatures, formulas.

If ALL are implemented: reply ONLY "NO_ISSUES_FOUND"
If anything missing/wrong: fix it in scorer/ Python files, then reply "ISSUES_FIXED: <list>"

DO NOT modify the .md file. DO NOT run git commands."""
    return prompt


def run_pi_instance(task_prompt: str, x: int, pi_path: str = "pi") -> dict:
    """
    Spawn a pi RPC instance, send the task, wait for completion.
    Returns {"issues_found": bool, "output": str, "error": str|None}
    """
    log(f"  [SPAWN] Starting pi instance for x={x}...")
    start_time = time.time()
    max_wait = 900  # 15 minutes max per instance

    try:
        proc = subprocess.Popen(
            [pi_path, "--mode", "rpc", "--model", PI_MODEL, "--no-session"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            cwd=os.getcwd(),
            bufsize=1,
        )

        # Send prompt (do NOT close stdin - pi RPC stays alive for streaming)
        cmd = json.dumps({"type": "prompt", "message": task_prompt}, ensure_ascii=False)
        proc.stdin.write(cmd + "\n")
        proc.stdin.flush()

        output_lines = []
        agent_ended = False
        response_received = False

        # Read stdout line by line until agent_end or timeout
        try:
            for line in proc.stdout:
                output_lines.append(line)
                elapsed = time.time() - start_time
                if elapsed > max_wait:
                    log(f"  [WARN] Max wait ({max_wait}s) exceeded, killing...")
                    break
                try:
                    event = json.loads(line.strip())
                    ev_type = event.get("type", "")
                    if ev_type == "response":
                        response_received = True
                        if not event.get("success", True):
                            log(f"  [WARN] pi rejected prompt: {json.dumps(event, ensure_ascii=False)[:200]}")
                    if ev_type == "agent_end":
                        agent_ended = True
                        log(f"  [INFO] agent_end received after {elapsed:.0f}s")
                        break
                    if ev_type == "error":
                        log(f"  [ERROR] pi error event: {json.dumps(event, ensure_ascii=False)[:300]}")
                except json.JSONDecodeError:
                    pass
        except Exception as e:
            log(f"  [WARN] stdout read error: {e}")

        # Now close stdin and wait for process
        try:
            proc.stdin.close()
        except Exception:
            pass

        # Ensure process is terminated
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            log("  [WARN] Process did not exit, killing...")
            proc.kill()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                pass

        # Read stderr
        try:
            stderr_output = proc.stderr.read()
        except Exception:
            stderr_output = ""

        full_output = "".join(output_lines)
        elapsed_total = time.time() - start_time

        # Extract the model's actual text response (delta/content from assistant messages)
        text_response = ""
        for line in output_lines:
            try:
                ev = json.loads(line.strip())
                if ev.get("type") == "message_update":
                    ae = ev.get("assistantMessageEvent", {})
                    if ae.get("type") == "text_delta":
                        text_response += ae.get("delta", "")
                    elif ae.get("type") == "text_end":
                        text_response = ae.get("content", text_response)
            except json.JSONDecodeError:
                pass
        text_response = text_response.strip()

        # Write output to a per-chunk file for inspection
        output_dir = "review_outputs"
        os.makedirs(output_dir, exist_ok=True)
        output_file = os.path.join(output_dir, f"lines_{x:05d}_{x+STEP:05d}.txt")
        with open(output_file, "w", encoding="utf-8") as f:
            f.write(f"=== Review of lines {x}-{x+STEP} ===\n")
            f.write(f"Elapsed: {elapsed_total:.0f}s, agent_ended={agent_ended}\n")
            f.write(f"Model response ({len(text_response)} chars):\n")
            f.write("-" * 60 + "\n")
            f.write(text_response[:5000] + "\n")
            f.write("-" * 60 + "\n")
            f.write(f"\nFull output ({len(full_output)} chars) saved below:\n")
            f.write(full_output[:20000])

        log(f"  [INFO] Instance done in {elapsed_total:.0f}s, agent_ended={agent_ended}, output_lines={len(output_lines)}, response={len(text_response)} chars")

        # Show last few lines of output for debugging
        if not agent_ended and len(output_lines) > 0:
            last_lines = output_lines[-3:]
            log(f"  [DEBUG] Last output lines: {[l.strip()[:150] for l in last_lines]}")
        if stderr_output and stderr_output.strip():
            log(f"  [DEBUG] stderr: {str(stderr_output)[:300]}")

        # Determine if issues were found:
        output_lower = full_output.lower()
        explicit_no_issues = (
            "no_issues_found" in output_lower
            or "no issues found" in output_lower
        )
        has_git_changes = git_has_changes()

        if has_git_changes:
            issues_found = True
        elif explicit_no_issues:
            issues_found = False
        else:
            issues_found = False

        if not agent_ended and not response_received:
            error_msg = f"pi instance did not respond within {max_wait}s"
            if stderr_output and str(stderr_output).strip():
                error_msg += f"; stderr: {str(stderr_output)[:200]}"
            return {"issues_found": False, "output": full_output[:3000], "stderr": str(stderr_output)[:1000], "agent_ended": False, "error": error_msg}

        return {
            "issues_found": issues_found,
            "output": full_output[:3000],
            "stderr": str(stderr_output)[:1000] if stderr_output else "",
            "agent_ended": agent_ended,
            "error": None,
        }

    except FileNotFoundError:
        return {
            "issues_found": False, "output": "", "stderr": "",
            "agent_ended": False,
            "error": "pi command not found. Make sure pi is installed and in PATH.",
        }
    except Exception as e:
        return {
            "issues_found": False, "output": "", "stderr": "",
            "agent_ended": False, "error": str(e),
        }


def main():
    log("=" * 60)
    log("Auto pi review task started")
    log(f"Framework: {FRAMEWORK_FILE}, Step: {STEP}, Max: {MAX_X}")
    log("=" * 60)

    # Check pi availability
    pi_path = shutil.which("pi.cmd") or shutil.which("pi")
    if not pi_path:
        log("[ERROR] pi command not found. Please install pi and add to PATH.")
        sys.exit(1)
    log(f"[OK] pi found at: {pi_path}")

    # Check git repo
    if not os.path.exists(".git"):
        log("[ERROR] Not a git repository. Please run from the project root.")
        sys.exit(1)

    # Load state
    state = load_state()
    x = state["current_x"]
    log(f"[START] Resume from x={x} ({state['total_iterations']} iters, {state['total_fixes']} fixes)")

    consecutive_no_issues = 0
    max_consecutive = 3

    while x <= MAX_X:
        log(f"\n{'-' * 40}")
        log(f"[REVIEW] Lines {x}-{x + STEP} ({x}/{MAX_X}, {x / MAX_X * 100:.1f}%)")

        # Read chunk
        chunk, actual_start, actual_end = read_framework_lines(x)
        if not chunk.strip():
            log("  [SKIP] Empty chunk, advancing...")
            x += STEP
            continue

        log(f"  Chunk: {len(chunk)} chars, lines {actual_start}-{actual_end}")

        # Build task
        task_prompt = build_task_prompt(x, chunk)

        # Record git state before
        was_clean_before = not git_has_changes()

        # Run pi instance
        result = run_pi_instance(task_prompt, x, pi_path)
        state["total_iterations"] += 1

        if result["error"]:
            log(f"  [ERROR] {result['error']}")
            log("  Waiting 30s before retry...")
            time.sleep(30)
            continue

        log(f"  Instance done (agent_ended={result['agent_ended']})")

        if result["issues_found"]:
            has_code_changes = git_has_changes()
            log(f"  [FIX] Issues found! (code_changes={has_code_changes})")
            
            if has_code_changes:
                ok = commit_changes(x, state["total_iterations"])
                if ok:
                    state["total_fixes"] += 1
                    state["current_x"] = x  # re-check same chunk
                else:
                    log("  [WARN] Commit failed, advancing to avoid loop.")
                    x += STEP
                    state["current_x"] = x
            else:
                log("  [WARN] No code changes detected, false positive. Advancing...")
                x += STEP
                state["current_x"] = x
            save_state(state)
            consecutive_no_issues = 0
            time.sleep(5)
        else:
            log("  [OK] No issues. Advancing to next chunk.")
            consecutive_no_issues += 1
            x += STEP
            state["current_x"] = x
            save_state(state)

            if consecutive_no_issues >= max_consecutive:
                log(f"  [FAST] {consecutive_no_issues} clean chunks in a row")

            time.sleep(2)

    log(f"\n{'=' * 60}")
    log(f"[DONE] Review complete at max line {MAX_X}")
    log(f"Total: {state['total_iterations']} iterations, {state['total_fixes']} fixes")
    log("=" * 60)


if __name__ == "__main__":
    main()
