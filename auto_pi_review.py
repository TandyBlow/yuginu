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
TIMEOUT_PER_INSTANCE = 600  # 10 minutes per pi instance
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
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def check_git_clean() -> bool:
    """Check if working tree has uncommitted changes."""
    result = subprocess.run(
        ["git", "diff", "--stat"], capture_output=True, text=True,
        encoding="utf-8", errors="replace", cwd=os.getcwd()
    )
    return result.stdout.strip() == ""


def git_has_changes() -> bool:
    """Check if there are any unstaged or staged changes."""
    result = subprocess.run(
        ["git", "status", "--porcelain"], capture_output=True, text=True,
        encoding="utf-8", errors="replace", cwd=os.getcwd()
    )
    return bool(result.stdout.strip())


def commit_changes(x: int, iteration: int):
    """Commit all changes."""
    subprocess.run(["git", "add", "-A"], capture_output=True,
                   encoding="utf-8", errors="replace", cwd=os.getcwd())
    msg = f"fix: spec alignment for lines {x}-{x + STEP} (iteration {iteration})"
    result = subprocess.run(
        ["git", "commit", "-m", msg], capture_output=True, text=True,
        encoding="utf-8", errors="replace", cwd=os.getcwd()
    )
    if result.returncode == 0:
        log(f"  [COMMIT] OK: {msg}")
    else:
        log(f"  [COMMIT] Skipped: {result.stderr.strip()}")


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
    prompt = f"""Please complete the following code review task carefully:

## Task
Review the scoring framework spec at {FRAMEWORK_FILE}, lines {x} to {x + STEP}.

The chunk starts with:
```
{chunk[:800]}
```

## Requirements
1. Check EVERY specification, data structure, algorithm, enum value, formula, and parameter described in this chunk.
2. Find the corresponding implementation in the scorer/ Python code directory.
3. Identify ALL cases where:
   - The spec describes something NOT implemented in code
   - The code implementation differs from the spec
   - The spec has enum values / fields / functions missing from code
4. Fix each issue found by modifying the scorer/ Python code.
5. After all fixes, run: git add -A && git commit -m "fix: spec alignment for lines {x}-{x+STEP}"

## IMPORTANT
- If EVERYTHING in this chunk is already correctly implemented in the code, respond with just: NO_ISSUES_FOUND
- If you find and fix issues, respond with: ISSUES_FIXED and list what you fixed
- DO NOT modify ygo_card_scoring_framework.md - only modify scorer/ Python files
- Ensure your fixes don't break existing functionality

Begin review now."""
    return prompt


def run_pi_instance(task_prompt: str, x: int, pi_path: str = "pi") -> dict:
    """
    Spawn a pi RPC instance, send the task, wait for completion.
    Returns {"issues_found": bool, "output": str, "error": str|None}
    """
    log(f"  [SPAWN] Starting pi instance for x={x}...")

    try:
        proc = subprocess.Popen(
            [pi_path, "--mode", "rpc", "--no-session"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            cwd=os.getcwd(),
            bufsize=1,
        )

        # Send prompt command
        cmd = json.dumps({"type": "prompt", "message": task_prompt}, ensure_ascii=False)
        proc.stdin.write(cmd + "\n")
        proc.stdin.flush()

        output_lines = []
        agent_ended = False

        try:
            for line in proc.stdout:
                output_lines.append(line)
                try:
                    event = json.loads(line.strip())
                    if event.get("type") == "agent_end":
                        agent_ended = True
                        break
                except json.JSONDecodeError:
                    pass
        except Exception as e:
            log(f"  [WARN] stdout read error: {e}")

        # Wait for process to finish
        try:
            proc.wait(timeout=30)
        except subprocess.TimeoutExpired:
            proc.kill()
            log("  [WARN] Process timed out during wait")

        # Check for stderr
        try:
            stderr_output = proc.stderr.read()
        except Exception:
            stderr_output = ""

        full_output = "".join(output_lines)

        # Determine if issues were found:
        # Method 1: Check output for keywords
        output_lower = full_output.lower()
        explicit_no_issues = (
            "no_issues_found" in output_lower
            or "no issues found" in output_lower
        )

        # Method 2: Check git for changes (most reliable)
        has_git_changes = git_has_changes()

        # Decision logic:
        # - If git has changes -> issues were found and fixed
        # - If no git changes AND explicit NO_ISSUES_FOUND -> no issues
        # - If no git changes but no explicit statement -> ambiguous, treat as no issues
        if has_git_changes:
            issues_found = True
        elif explicit_no_issues:
            issues_found = False
        else:
            # No changes and no explicit statement - likely no issues
            issues_found = False

        return {
            "issues_found": issues_found,
            "output": full_output[:3000],
            "stderr": str(stderr_output)[:1000] if stderr_output else "",
            "agent_ended": agent_ended,
            "error": None,
        }

    except FileNotFoundError:
        return {
            "issues_found": False,
            "output": "",
            "stderr": "",
            "agent_ended": False,
            "error": "pi command not found. Make sure pi is installed and in PATH.",
        }
    except Exception as e:
        return {
            "issues_found": False,
            "output": "",
            "stderr": "",
            "agent_ended": False,
            "error": str(e),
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
            log("  [FIX] Issues found and fixed! Re-reviewing same chunk...")
            if git_has_changes():
                commit_changes(x, state["total_iterations"])
                state["total_fixes"] += 1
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
