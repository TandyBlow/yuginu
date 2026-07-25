#!/usr/bin/env python3
"""
auto_pi_card_review.py — 逐卡ICP计算 + pi自动修复

遍历 cards.cdb 中每一张卡，用 scorer 代码计算 ICP。
若解析/计算过程中出现任何异常，启动 pi 实例去修复 scorer 代码，
修复后重新解析/计算，直到成功为止，然后继续下一张卡。

参考 auto_pi_review.py 的 pi 启动模式和状态保存机制。

用法:
    python auto_pi_card_review.py
"""

import subprocess
import json
import sys
import os
import time
import shutil
import traceback
import sqlite3
import threading
from datetime import datetime

# ============ Configuration ============
CDB_PATH = "cards.cdb"
STRINGS_PATH = "strings.conf"
STATE_FILE = "auto_pi_card_review_state.json"
LOG_FILE = "auto_pi_card_review.log"
PI_MODEL = "deepseek-v4-flash"
MAX_FIX_RETRIES = 5                     # max pi fix attempts per card
PI_TIMEOUT = 1800                        # max seconds per pi instance (30 min, complex fixes need time)
# =======================================

# Ensure scorer is importable
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "scorer"))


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
    return {
        "current_index": 0,
        "total_processed": 0,
        "total_success": 0,
        "total_failures": 0,
        "total_fixes": 0,
        "results": [],
    }


def save_state(state: dict):
    tmp = STATE_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
    os.replace(tmp, STATE_FILE)


def check_git_has_changes() -> bool:
    """Check if scorer/ code has any changes (for logging only, git ops handled by auto_pi_review.py)."""
    result = subprocess.run(
        ["git", "status", "--porcelain", "scorer/"],
        capture_output=True, text=True,
        encoding="utf-8", errors="replace", cwd=os.getcwd(),
    )
    return bool(result.stdout.strip())


def build_fix_prompt(card_id: int, card_name: str, effect_text: str,
                     exc_type: str, exc_msg: str, traceback_str: str) -> str:
    """Build the task prompt for pi to fix a card parsing/scoring issue."""
    # Truncate long texts
    effect_preview = effect_text[:2000] if effect_text else "(empty)"
    tb_preview = traceback_str[:3000]

    prompt = f"""Fix the scorer code so it can parse card {card_id} ("{card_name}") without throwing exceptions.

Card info:
- ID: {card_id}
- Name: {card_name}
- Effect text (first 2000 chars):
```
{effect_preview}
```

The scorer threw this exception:
- Type: {exc_type}
- Message: {exc_msg}

Traceback (first 3000 chars):
```
{tb_preview}
```

Your task:
1. Read the relevant scorer Python files (parser/ and scoring/ directories)
2. Find what causes this exception
3. Fix the code so this card (and similar cards) can be parsed and scored without crashing
4. Make MINIMAL, targeted fixes — do not rewrite entire files
5. After fixing, reply ONLY:
   "FIXED: <brief description of what you changed>"

DO NOT modify .md files. DO NOT run git commands. DO NOT run the scorer — I will test it.
Fix ONLY the Python code in scorer/ directory."""
    return prompt


def build_anomaly_fix_prompt(
    card_id: int, card_name: str, effect_text: str,
    anomaly_type: str, anomaly_desc: str,
) -> str:
    """Build the task prompt for pi to fix a semantic anomaly (no exception thrown)."""
    effect_preview = effect_text[:2000] if effect_text else "(empty)"

    anomaly_labels = {
        "ANOMALY_NO_EFFECTS_PARSED": (
            "The card has non-empty effect text, but segment_effects() returned zero Effect objects. "
            "This means the parser failed to recognize the card's effect structure. "
            "Common causes: (a) text is flavor/lore only (no actual game effect), "
            "(b) very short text like '由「XX」的效果特殊召唤' has no trigger pattern match, "
            "(c) the effect segmentation regex in trigger_detector.py missed a text pattern. "
            "Check trigger_detector.py detect_trigger() and parse_effect_parts() for missing patterns."
        ),
        "ANOMALY_EMPTY_ATOMS": (
            "Effects were detected but all of them have zero atoms. "
            "Common causes: (a) PASSIVE (continuous) effects where atom_extractor.py doesn't extract "
            "ATK/DEF modifiers or lock atoms, (b) ON_END_PHASE / ON_ACTIVATION_CONDITIONAL triggers "
            "without matching atom patterns, (c) IGNITION effects missing atom regex patterns. "
            "Check atom_extractor.py for missing extraction patterns."
        ),
        "ANOMALY_PARTIAL_ATOMS": (
            "Some effects have atoms but others don't. Only the effects listed as empty are broken \u2014 "
            "the effects listed as 'ok' parsed correctly. "
            "Common causes: (a) a summon restriction / condition text was parsed as Effect 1 "
            "but has no atoms (check _strip_preamble() and _segment_text() in text_parser.py), "
            "(b) atom_extractor handles some trigger types but misses others on the SAME card. "
            "Study the empty effect IDs' trigger conditions and text patterns, compare with the "
            "working effects. Check text_parser.py first (preamble), then atom_extractor.py."
        ),
        "ANOMALY_UNKNOWN_TRIGGER": (
            "One or more effects have trigger_condition = UNKNOWN (or None). "
            "This means trigger_detector.py's detect_trigger() could not match the effect text "
            "to any known trigger condition pattern. The effect text likely uses a wording or "
            "structure that isn't covered by existing regex patterns. "
            "Check trigger_detector.py for missing trigger patterns."
        ),
        "ANOMALY_FALLBACK_ATOMS": (
            "One or more atoms have a fallback/unspecified type like SS_UNSPECIFIED. "
            "This means atom_extractor.py recognized a special summon action but couldn't "
            "determine the source location (hand/deck/GY/banish/extra). This leads to inaccurate "
            "scoring because source location multipliers differ significantly. "
            "Check atom_extractor.py for missing source-location disambiguation patterns."
        ),
        "ANOMALY_ICP_ZERO": (
            "ICP computed as exactly 0.0. This could mean: (a) the card genuinely has no value, "
            "(b) the parser failed to extract effects/atoms, or (c) a scoring bug zeroed everything. "
            "Check icp.py and the effect parsing pipeline for this card's text pattern."
        ),
        "ANOMALY_ICP_NEGATIVE": (
            "ICP computed as a negative number. This should NEVER happen (ICP is clamped to [0,10]). "
            "This indicates a bug in icp.py's penalty calculations where self-lock or cost penalties "
            "excessively outweigh the card's positive value. Check _use_restriction_penalty, "
            "_self_destruct_design_cost, and self-lock penalty logic."
        ),
        "ANOMALY_ICP_OVER_10": (
            "ICP exceeds 10.0 (the theoretical maximum). This indicates a bug in icp.py where "
            "atom values are being over-counted or multipliers are being applied incorrectly. "
            "Check the ICP aggregation logic and clamp() calls."
        ),
        "ANOMALY_SELF_SUMMON_NO_TRIGGER_SOURCE_SCOPE": (
            "The card has an effect with trigger_condition = ON_SUMMON or ON_SPECIAL_SUMMON, "
            "and the effect text describes SELF-summon semantics (e.g. '这张卡...召唤的场合', "
            "'这张卡特殊召唤成功时'). But the effect has NO trigger_constraint with "
            "constraint_type='TRIGGER_SOURCE_SCOPE'. "
            "This is a parser bug in trigger_detector.py / text_parser.py: a self-summon trigger "
            "should get trigger_constraint = TriggerConstraint(constraint_type='TRIGGER_SOURCE_SCOPE', "
            "scope=ScopeCondition(scope_type='EXACT_NAME', value=<card name>)) so that downstream "
            "TI matching (syn.py _calc_ti) only counts THIS card's own summon as the trigger, "
            "not any card's summon. Without this constraint, TI treats the effect as a generic "
            "listener and inflates other cards' TI scores. "
            "Fix: in the trigger extraction code (trigger_detector.py detect_trigger() or wherever "
            "TriggerConstraint is built for ON_SUMMON/ON_SPECIAL_SUMMON), detect self-summon text "
            "patterns ('这张卡'+summon verb, '召唤成功的场合' with self subject) and attach a "
            "TRIGGER_SOURCE_SCOPE(EXACT_NAME=self) constraint. Make MINIMAL changes."
        ),
        "ANOMALY_OTHER_SUBJECT_NO_TRIGGER_SOURCE_SCOPE": (
            "The card has an effect with trigger_condition = ON_SUMMON or ON_SPECIAL_SUMMON, "
            "and the effect text has an OTHER-subject qualifier (an archetype 「XX」, race, or "
            "attribute name appearing right before the summon verb, e.g. '「K9」怪兽特殊召唤的场合', "
            "'战士族怪兽召唤的场合'). But the effect has NO trigger_constraint with "
            "constraint_type='TRIGGER_SOURCE_SCOPE'. "
            "This is a parser bug: per framework §2.4.2, such triggers must get "
            "TriggerConstraint(constraint_type='TRIGGER_SOURCE_SCOPE', "
            "scope=ScopeCondition(scope_type='ARCHETYPE'/'RACE'/'ATTRIBUTE', value=<qualifier>)). "
            "Without it, TI treats the effect as a generic listener → TI inflation. "
            "Fix: in the trigger extraction code, detect archetype/race/attribute qualifiers "
            "before the summon verb in ON_SUMMON/ON_SPECIAL_SUMMON effects and attach the "
            "appropriate TRIGGER_SOURCE_SCOPE constraint. Make MINIMAL changes."
        ),
    }

    guidance = anomaly_labels.get(anomaly_type, f"Semantic anomaly: {anomaly_type}")

    prompt = f"""Fix the scorer code so it correctly parses card {card_id} ("{card_name}").

Problem: {anomaly_type}
Details: {anomaly_desc}

Card info:
- ID: {card_id}
- Name: {card_name}
- Effect text (first 2000 chars):
```
{effect_preview}
```

Diagnosis guide:
{guidance}

Your task:
1. Read the relevant scorer Python files (parser/ and scoring/ directories)
2. Understand why this card's text is not being parsed correctly
3. Fix the code so the card's effects and atoms are extracted and scored properly
4. Make MINIMAL, targeted fixes — do not rewrite entire files
5. After fixing, reply ONLY:
   "FIXED: <brief description of what you changed>"

DO NOT modify .md files. DO NOT run git commands. DO NOT run the scorer — I will test it.
Fix ONLY the Python code in scorer/ directory."""
    return prompt


def _force_kill_process(proc: subprocess.Popen):
    """Force-kill a subprocess with escalating methods."""
    import signal
    try:
        proc.kill()
        proc.wait(timeout=5)
        return
    except Exception:
        pass
    try:
        os.kill(proc.pid, signal.SIGTERM)
        proc.wait(timeout=5)
        return
    except Exception:
        pass
    try:
        subprocess.run(['taskkill', '/F', '/T', '/PID', str(proc.pid)],
                       capture_output=True, timeout=10)
        proc.wait(timeout=3)
    except Exception:
        log(f"  [ERROR] Could not force-kill process {proc.pid}")


def commit_changes(card_id: int, attempt: int) -> bool:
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
        for root, dirs, files in os.walk("."):
            for f in files:
                if f.lower() == bad_name.lower():
                    bad_path = os.path.join(root, f)
                    if ".git" not in bad_path:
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

    msg = f"fix: card {card_id} parsing/scoring (attempt {attempt})"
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


def run_pi_instance(task_prompt: str, pi_path: str = "pi") -> dict:
    """Spawn a pi RPC instance, send the fix task, wait for completion.
    Uses a reader thread + watchdog timer to avoid hanging on silent pi failures.
    Returns dict with keys: issues_found, output, stderr, agent_ended, error
    """
    log(f"  [SPAWN] Starting pi instance...")
    start_time = time.time()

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

        cmd = json.dumps({"type": "prompt", "message": task_prompt}, ensure_ascii=False)
        try:
            proc.stdin.write(cmd + "\n")
            proc.stdin.flush()
        except Exception as e:
            log(f"  [ERROR] Failed to write prompt: {e}")
            _force_kill_process(proc)
            return {"issues_found": False, "output": "", "stderr": str(e),
                    "agent_ended": False, "tool_calls_detected": False,
                    "error": f"Failed to write prompt: {e}"}

        output_lines: list[str] = []

        # Use threading.Event for watchdog timeout + mutable containers for reader state
        agent_ended_ev = threading.Event()
        reader_error_ref = [None]
        response_received_ref = [False]
        tool_calls_detected_ref = [False]

        def reader_thread():
            """Read stdout lines in a daemon thread. Sets agent_ended_ev on agent_end or EOF/error."""
            try:
                for line in proc.stdout:
                    output_lines.append(line)
                    try:
                        event = json.loads(line.strip())
                        ev_type = event.get("type", "")
                        if ev_type == "response":
                            response_received_ref[0] = True
                        if ev_type == "agent_end":
                            agent_ended_ev.set()
                            return
                        if ev_type == "error":
                            log(f"  [ERROR] pi error: {json.dumps(event, ensure_ascii=False)[:300]}")
                        if ev_type in ("tool_call_start", "tool_use"):
                            tool_calls_detected_ref[0] = True
                    except json.JSONDecodeError:
                        pass
            except Exception as e:
                reader_error_ref[0] = e
            finally:
                # Ensure main doesn't wait forever — EOF/error also unblocks
                agent_ended_ev.set()

        # Start reader daemon thread
        rt = threading.Thread(target=reader_thread, daemon=True)
        rt.start()

        # Wait for agent_end with timeout (watchdog)
        finished = agent_ended_ev.wait(timeout=PI_TIMEOUT)
        timed_out = not finished

        if timed_out:
            elapsed = time.time() - start_time
            log(f"  [WARN] Max wait ({PI_TIMEOUT}s) exceeded (got {len(output_lines)} lines), killing...")
            _force_kill_process(proc)
        else:
            elapsed = time.time() - start_time
            log(f"  [INFO] agent_end received after {elapsed:.0f}s")

        # Cleanup: close stdin and wait for process or kill it
        try:
            proc.stdin.close()
        except Exception:
            pass

        try:
            proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            log("  [WARN] Process did not exit, killing...")
            _force_kill_process(proc)

        try:
            stderr_output = proc.stderr.read()
        except Exception:
            stderr_output = ""

        full_output = "".join(output_lines)
        elapsed_total = time.time() - start_time

        agent_ended = finished and not timed_out and not reader_error_ref[0]
        response_received = response_received_ref[0]
        tool_calls_detected = tool_calls_detected_ref[0]

        # Extract the model's text response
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

        # Save output for inspection
        output_dir = "card_review_outputs"
        os.makedirs(output_dir, exist_ok=True)
        output_file = os.path.join(output_dir, f"card_fix_{int(time.time())}.txt")
        with open(output_file, "w", encoding="utf-8") as f:
            f.write(f"=== PI Fix Instance ===\n")
            f.write(f"Elapsed: {elapsed_total:.0f}s, agent_ended={agent_ended}\n")
            f.write(f"Model response ({len(text_response)} chars):\n")
            f.write("-" * 60 + "\n")
            f.write(text_response[:5000] + "\n")
            f.write("-" * 60 + "\n")
            f.write(full_output[:20000])

        log(f"  [INFO] Instance done in {elapsed_total:.0f}s, tool_calls={tool_calls_detected}, "
            f"agent_ended={agent_ended}, response={len(text_response)} chars")

        if not agent_ended and not response_received:
            error_msg = (f"pi instance did not respond within {PI_TIMEOUT}s"
                         f" (reader_error={reader_error_ref[0]})")
            if stderr_output and str(stderr_output).strip():
                error_msg += f"; stderr: {str(stderr_output)[:200]}"
            return {"issues_found": False, "output": full_output[:3000],
                    "stderr": str(stderr_output)[:1000], "agent_ended": False,
                    "tool_calls_detected": False, "error": error_msg}

        # Check if pi actually made changes
        has_code_changes = check_git_has_changes()

        return {
            "issues_found": has_code_changes or tool_calls_detected,
            "output": full_output[:3000],
            "stderr": str(stderr_output)[:1000] if stderr_output else "",
            "agent_ended": agent_ended,
            "tool_calls_detected": tool_calls_detected,
            "error": None,
        }

    except FileNotFoundError:
        return {
            "issues_found": False, "output": "", "stderr": "",
            "agent_ended": False, "tool_calls_detected": False,
            "error": "pi command not found. Make sure pi is installed and in PATH.",
        }
    except Exception as e:
        return {
            "issues_found": False, "output": "", "stderr": "",
            "agent_ended": False, "tool_calls_detected": False, "error": str(e),
        }


def compute_icp_for_card(card_id: int) -> tuple:
    """
    Try to parse and compute ICP for a single card.
    Returns (ok: bool, icp_value: float|None, anomaly_info: str|None)

    ok=True, anomaly_info=None  → everything fine
    ok=True, anomaly_info=str   → ICP computed but semantic anomaly detected (triggers pi fix)
    ok=False, anomaly_info=str  → exception thrown (triggers pi fix)
    """
    from database.card_db import CardDatabase
    from parser.text_parser import segment_effects
    from scoring.icp import calculate_icp

    db = CardDatabase(CDB_PATH, STRINGS_PATH)
    card = db.get_card(card_id)
    if card is None:
        return False, None, f"Card {card_id} not found in database"

    card_name = card.name or f"ID_{card_id}"
    effect_text = card.effect_text or ""

    # --- Step 1: Parse effects ---
    try:
        card.effects = segment_effects(card)
    except Exception as e:
        exc_type = type(e).__name__
        exc_msg = str(e)[:500]
        tb_str = traceback.format_exc()
        return False, None, f"PARSE_ERROR|{exc_type}|{exc_msg}|{tb_str}|{card_name}|{effect_text[:2000]}"

    # --- Semantic anomaly check A: non-empty text but zero effects parsed ---
    # Normal Monsters (monster_type == NORMAL) have flavor text only — skip this check
    monster_type = getattr(card, 'monster_type', None)
    is_normal_monster = (monster_type is not None
                         and hasattr(monster_type, 'name')
                         and monster_type.name == 'NORMAL')
    if effect_text.strip() and len(card.effects) == 0:
        if is_normal_monster:
            # Normal Monster with lore text — expected, don't flag
            pass
        else:
            anomaly = (f"ANOMALY_NO_EFFECTS_PARSED|card has {len(effect_text)} chars of effect text "
                       f"but segment_effects returned 0 effects|"
                       f"{card_name}|{effect_text[:2000]}")
            return True, 0.0, anomaly

    # --- Semantic anomaly check B: effects exist but all atoms are empty ---
    total_atoms = sum(len(e.atoms) for e in card.effects)
    if len(card.effects) > 0 and total_atoms == 0:
        anomaly = (f"ANOMALY_EMPTY_ATOMS|{len(card.effects)} effects parsed but 0 atoms total|"
                   f"{card_name}|{effect_text[:2000]}")
        return True, 0.0, anomaly

    # --- Semantic anomaly check B2: some effects have atoms, some don't (partial) ---
    empty_eff_ids = [e.id for e in card.effects if len(e.atoms) == 0]
    nonempty_eff_ids = [e.id for e in card.effects if len(e.atoms) > 0]
    if empty_eff_ids and nonempty_eff_ids:
        anomaly = (f"ANOMALY_PARTIAL_ATOMS|empty effects={empty_eff_ids}, "
                   f"ok effects={nonempty_eff_ids} ({total_atoms} atoms total)|"
                   f"{card_name}|{effect_text[:2000]}")
        # Still proceed to ICP \u2014 card is partially usable, just flag the gap
        partial_anomaly = anomaly
    else:
        partial_anomaly = None

    # --- Semantic anomaly check B3: UNKNOWN trigger conditions ---
    unknown_tc_ids = [
        e.id for e in card.effects
        if (e.trigger_condition is None
            or (hasattr(e.trigger_condition, 'name') and e.trigger_condition.name == 'UNKNOWN'))
    ]
    if unknown_tc_ids:
        tc_anomaly = (f"ANOMALY_UNKNOWN_TRIGGER|effect IDs with UNKNOWN trigger: {unknown_tc_ids}|"
                      f"{card_name}|{effect_text[:2000]}")
    else:
        tc_anomaly = None

    # --- Semantic anomaly check B4: fallback/unspecified atom types ---
    fallback_atom_info = []
    for e in card.effects:
        for a in e.atoms:
            at = a.type or ''
            if 'UNSPECIFIED' in at.upper() or 'FALLBACK' in at.upper() or 'UNKNOWN' in at.upper():
                fallback_atom_info.append(f"E{e.id}:{at}")
    if fallback_atom_info:
        atom_fb_anomaly = (f"ANOMALY_FALLBACK_ATOMS|fallback atoms: {fallback_atom_info}|"
                           f"{card_name}|{effect_text[:2000]}")
    else:
        atom_fb_anomaly = None

    # --- Semantic anomaly check B5: self-summon trigger missing TRIGGER_SOURCE_SCOPE ---
    # A trigger like ON_SUMMON/ON_SPECIAL_SUMMON where the effect text says
    # "这张卡...召唤的场合" (self-summon semantics) but has no TRIGGER_SOURCE_SCOPE
    # constraint. Without it, TI treats it as a generic listener that ANY card's
    # summon can trigger → TI inflation.
    import re as _re
    self_summon_trigger_ids = []
    generic_summon_trigger_ids = []
    for e in card.effects:
        tc_name = e.trigger_condition.name if hasattr(e.trigger_condition, 'name') else ""
        if tc_name not in ("ON_SUMMON", "ON_SPECIAL_SUMMON"):
            continue
        tc = getattr(e, 'trigger_constraint', None)
        has_source_scope = (tc is not None
                            and getattr(tc, 'constraint_type', '') == 'TRIGGER_SOURCE_SCOPE')
        if has_source_scope:
            continue  # already has scope, good
        # Check effect text for self-summon semantics.
        # trigger semantics live in condition_text (e.g. "这张卡召唤成功的场合");
        # effect_text is the action body. Check both, prefer condition_text.
        e_text = ""
        if hasattr(e, 'condition_text') and e.condition_text:
            e_text = e.condition_text
        if not e_text and hasattr(e, 'effect_text') and e.effect_text:
            e_text = e.effect_text
        # Pattern: "这张卡" + summon verb, or "召唤成功" referring to self
        # Also check for archetype/race/attribute qualifier that should be TRIGGER_SOURCE_SCOPE
        self_patterns = [
            r'这张卡[^\s]{0,10}(召唤|特殊召唤|通常召唤)',
            r'(召唤|特殊召唤|通常召唤)[^\s]{0,10}成功的场合',
            r'这张卡[^\s]{0,5}(特殊召唤|召唤)[^\s]{0,5}(できる|可能)',
        ]
        # Pattern: other-subject summon → should have TRIGGER_SOURCE_SCOPE
        # e.g. "自己场上の「XX」怪兽が特殊召唤された场合" or "XX族怪兽が召唤された场合"
        other_subject_patterns = [
            r'「([^」]+)」怪兽.{0,10}(召唤|特殊召唤)',
            r'([一-鿿]+族).{0,10}(召唤|特殊召唤)',
            r'([一-鿿]+属性).{0,10}(召唤|特殊召唤)',
        ]
        is_self_summon = any(_re.search(p, e_text) for p in self_patterns)
        has_other_subject = any(_re.search(p, e_text) for p in other_subject_patterns)
        if is_self_summon:
            self_summon_trigger_ids.append(e.id)
        elif has_other_subject:
            generic_summon_trigger_ids.append(e.id)

    if self_summon_trigger_ids:
        trigger_scope_anomaly = (
            f"ANOMALY_SELF_SUMMON_NO_TRIGGER_SOURCE_SCOPE|"
            f"effects {self_summon_trigger_ids} have ON_SUMMON/ON_SPECIAL_SUMMON "
            f"with self-summon semantics but no TRIGGER_SOURCE_SCOPE constraint. "
            f"Without it, TI treats them as generic listeners → TI inflation.|"
            f"{card_name}|{effect_text[:2000]}")
    elif generic_summon_trigger_ids:
        trigger_scope_anomaly = (
            f"ANOMALY_OTHER_SUBJECT_NO_TRIGGER_SOURCE_SCOPE|"
            f"effects {generic_summon_trigger_ids} have ON_SUMMON/ON_SPECIAL_SUMMON "
            f"with other-subject (archetype/race/attribute) qualifier in text "
            f"but no TRIGGER_SOURCE_SCOPE constraint.|"
            f"{card_name}|{effect_text[:2000]}")
    else:
        trigger_scope_anomaly = None

    # --- Step 2: Calculate ICP ---
    try:
        icp_val = calculate_icp(card, deck=[card])
    except Exception as e:
        exc_type = type(e).__name__
        exc_msg = str(e)[:500]
        tb_str = traceback.format_exc()
        return False, None, f"ICP_ERROR|{exc_type}|{exc_msg}|{tb_str}|{card_name}|{effect_text[:2000]}"

    # --- Semantic anomaly check C: ICP == 0 (may be legit, but worth flagging) ---
    if icp_val == 0.0:
        anomaly = (f"ANOMALY_ICP_ZERO|ICP={icp_val}, {len(card.effects)} effects, "
                   f"{total_atoms} atoms|"
                   f"{card_name}|{effect_text[:2000]}")
        return True, icp_val, anomaly

    # --- Semantic anomaly check D: ICP < 0 (should never happen) ---
    if icp_val < 0:
        anomaly = (f"ANOMALY_ICP_NEGATIVE|ICP={icp_val}, {len(card.effects)} effects, "
                   f"{total_atoms} atoms|"
                   f"{card_name}|{effect_text[:2000]}")
        return True, icp_val, anomaly

    # --- Semantic anomaly check E: ICP > 10 (exceeds max) ---
    if icp_val > 10:
        anomaly = (f"ANOMALY_ICP_OVER_10|ICP={icp_val}, {len(card.effects)} effects, "
                   f"{total_atoms} atoms|"
                   f"{card_name}|{effect_text[:2000]}")
        return True, icp_val, anomaly

    # Combine multiple semantic anomalies: return the first found (priority order)
    combined_anomaly = (partial_anomaly or tc_anomaly or atom_fb_anomaly
                        or trigger_scope_anomaly)
    return True, icp_val, combined_anomaly


def get_all_card_ids() -> list[int]:
    """Get all card IDs from the database, ordered by id."""
    conn = sqlite3.connect(CDB_PATH)
    cursor = conn.execute("SELECT id FROM datas ORDER BY id")
    ids = [row[0] for row in cursor.fetchall()]
    conn.close()
    return ids


def main():
    log("=" * 60)
    log("Auto pi card review started")
    log(f"Database: {CDB_PATH}, Strings: {STRINGS_PATH}")
    log(f"Max fix retries per card: {MAX_FIX_RETRIES}")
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

    # Check database
    if not os.path.exists(CDB_PATH):
        log(f"[ERROR] Database not found: {CDB_PATH}")
        sys.exit(1)
    if not os.path.exists(STRINGS_PATH):
        log(f"[ERROR] Strings file not found: {STRINGS_PATH}")
        sys.exit(1)

    # Load all card IDs
    log("Loading card IDs from database...")
    all_ids = get_all_card_ids()
    total_cards = len(all_ids)
    log(f"[OK] Found {total_cards} cards in database")

    # Load state
    state = load_state()
    idx = state["current_index"]
    log(f"[START] Resume from index={idx} (card #{idx+1}/{total_cards})")
    log(f"  Processed: {state['total_processed']}, Success: {state['total_success']}, "
        f"Failures: {state['total_failures']}, Fixes: {state['total_fixes']}")

    # Pre-import scorer modules once (they'll be reloaded via importlib if pi fixes them)
    import importlib
    import scorer.scoring.icp as icp_mod
    import scorer.parser.text_parser as parser_mod

    def reload_all_scorer_modules():
        """Reload ALL scorer modules, including both package-path and direct-path entries.
        compute_icp_for_card() uses 'from parser.text_parser import ...' (direct-path),
        but the pre-imports use 'import scorer.parser.text_parser' (package-path).
        Both entries in sys.modules must be refreshed together."""
        # Collect all scorer-related module names from sys.modules
        scorer_modules = sorted(
            [name for name in sys.modules
             if name.startswith(('scorer.', 'parser.', 'scoring.', 'database.', 'model.', 'registry.', 'context.'))
             and not name.startswith('scorer.scoring')],
            key=lambda n: (n.count('.'), len(n)), reverse=True  # deepest first for dependency order
        )
        for mod_name in scorer_modules:
            try:
                importlib.reload(sys.modules[mod_name])
            except Exception:
                pass  # some modules may not be reloadable

    while idx < total_cards:
        card_id = all_ids[idx]
        log(f"\n{'-' * 50}")
        log(f"[CARD {idx+1}/{total_cards}] ID={card_id} "
            f"({(idx+1)/total_cards*100:.1f}%)")

        # Try to compute ICP, with pi fix loop on failure
        success = False
        icp_value = None

        for attempt in range(MAX_FIX_RETRIES + 1):
            if attempt > 0:
                log(f"  [RETRY] Attempt {attempt}/{MAX_FIX_RETRIES}")

            success, icp_value, anomaly_info = compute_icp_for_card(card_id)

            if success and anomaly_info is None:
                log(f"  [OK] ICP = {icp_value}")
                state["total_success"] += 1
                break

            if success and anomaly_info is not None:
                # Semantic anomaly: ICP computed but something looks wrong
                anomaly_type = anomaly_info.split("|")[0]
                log(f"  [WARN] ICP={icp_value} but {anomaly_type}")
            else:
                log(f"  [FAIL] Attempt {attempt}: {anomaly_info[:300] if anomaly_info else 'unknown'}")

            error_info = anomaly_info

            if attempt >= MAX_FIX_RETRIES:
                log(f"  [GIVEUP] Max retries ({MAX_FIX_RETRIES}) reached for card {card_id}")
                state["total_failures"] += 1
                break

            # Parse error/anomaly details for the pi prompt
            # Format: "TYPE|desc|...|card_name|effect_text"
            # ERROR format: "PARSE_ERROR|exc_type|exc_msg|tb_str|card_name|effect_text"
            # ANOMALY format: "ANOMALY_xxx|description|card_name|effect_text"
            parts = error_info.split("|", 5) if error_info else []
            error_stage = parts[0] if parts else "UNKNOWN"

            if error_stage.startswith("ANOMALY"):
                # Anomaly: "ANOMALY_xxx|description|card_name|effect_text"
                anomaly_type = error_stage
                anomaly_desc = parts[1] if len(parts) > 1 else ""
                card_name = parts[2] if len(parts) > 2 else f"ID_{card_id}"
                effect_text = parts[3] if len(parts) > 3 else ""
                exc_type = anomaly_type
                exc_msg = anomaly_desc
                tb_str = ""

                # Build anomaly fix prompt
                task_prompt = build_anomaly_fix_prompt(
                    card_id, card_name, effect_text,
                    anomaly_type, anomaly_desc,
                )
                log(f"  [PI] Asking pi to fix: {anomaly_type}: {anomaly_desc[:150]}")
            else:
                # Error: "PARSE_ERROR|exc_type|exc_msg|tb_str|card_name|effect_text"
                exc_type = parts[1] if len(parts) > 1 else "Unknown"
                exc_msg = parts[2] if len(parts) > 2 else ""
                tb_str = parts[3] if len(parts) > 3 else ""
                card_name = parts[4] if len(parts) > 4 else f"ID_{card_id}"
                effect_text = parts[5] if len(parts) > 5 else ""

                task_prompt = build_fix_prompt(
                    card_id, card_name, effect_text,
                    exc_type, exc_msg, tb_str,
                )
                log(f"  [PI] Asking pi to fix: {exc_type}: {exc_msg[:150]}")

            # Run pi to fix
            result = run_pi_instance(task_prompt, pi_path)
            state["total_fixes"] += 1

            if result["error"]:
                log(f"  [PI-ERROR] {result['error']}")
                time.sleep(10)
                continue

            has_code_changes = check_git_has_changes()
            had_tool_calls = result.get('tool_calls_detected', False)
            log(f"  [PI-DONE] agent_ended={result['agent_ended']}, code_changes={has_code_changes}, tool_calls={had_tool_calls}")

            # If pi made changes, commit them and reload modules
            if has_code_changes or had_tool_calls:
                if has_code_changes:
                    log(f"  [PI] Changes detected in scorer/, committing...")
                    ok = commit_changes(card_id, attempt)
                    if not ok:
                        log(f"  [WARN] Commit failed, but changes exist — reloading anyway.")
                else:
                    log(f"  [PI] Pi used tools but git shows no changes (may be committed by a concurrent process). Reloading modules...")
                # Reload ALL scorer modules so the fix takes effect
                try:
                    reload_all_scorer_modules()
                except Exception as reload_err:
                    log(f"  [WARN] Module reload failed: {reload_err}")
            else:
                log(f"  [PI] No code changes made by pi, retrying...")

            time.sleep(3)

        # Record result
        state["total_processed"] += 1
        state["results"].append({
            "card_id": card_id,
            "success": success,
            "icp": icp_value,
            "anomaly": anomaly_info.split("|")[0] if anomaly_info and success else None,
        })
        # Trim results to last 1000 to avoid huge state file
        if len(state["results"]) > 1000:
            state["results"] = state["results"][-1000:]

        # Advance to next card
        idx += 1
        state["current_index"] = idx
        save_state(state)

        # Brief pause between cards
        time.sleep(0.5)

    log(f"\n{'=' * 60}")
    log(f"[DONE] All {total_cards} cards processed!")
    log(f"  Total processed: {state['total_processed']}")
    log(f"  Success: {state['total_success']}")
    log(f"  Failures: {state['total_failures']}")
    log(f"  Total pi fixes invoked: {state['total_fixes']}")

    # Show anomaly type breakdown from results
    anomaly_counts = {}
    for r in state["results"]:
        if r.get("anomaly"):
            atype = r["anomaly"].split("|")[0]
            anomaly_counts[atype] = anomaly_counts.get(atype, 0) + 1
    if anomaly_counts:
        log(f"\n  Anomaly breakdown:")
        for atype, count in sorted(anomaly_counts.items(), key=lambda x: -x[1]):
            log(f"    {count:>6}  {atype}")
    log("=" * 60)

    # Save final state
    save_state(state)


if __name__ == "__main__":
    main()
