#!/usr/bin/env python3
"""
auto_pi_framework_review.py — 框架级ICP合理性审查 + pi自动修复

与 auto_pi_card_review.py 的区别：
- 前者修复解析失败（parser层异常/语义异常）
- 本脚本修复"解析成功但ICP分值明显不合理"的框架层问题（scoring/icp.py、probability_tables.py等）

审查流程：
1. 遍历 cards.cdb 中每一张卡，用 scorer 计算 ICP
2. 对每张卡的 ICP 做"合理性检查"（启发式规则 + 统计异常检测）
3. 若不合理 → 启动 pi 实例去修复框架代码
4. 修复后重新评分验证，不合理则重复
5. 支持断点续跑

用法:
    python auto_pi_framework_review.py [--start IDX] [--dry-run] [--max-fix N]
"""

import subprocess
import json
import sys
import os
import time
import shutil
import sqlite3
import threading
import re
import importlib
from datetime import datetime
from dataclasses import dataclass, field
from typing import Optional

# ============ Configuration ============
CDB_PATH = "cards.cdb"
STRINGS_PATH = "strings.conf"
STATE_FILE = "auto_pi_framework_review_state.json"
LOG_FILE = "auto_pi_framework_review.log"
PI_MODEL = "deepseek-v4-flash"
MAX_FIX_RETRIES = 3                    # max pi fix attempts per card
PI_TIMEOUT = 1800                      # max seconds per pi instance
# =======================================

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "scorer"))


# ── logging ────────────────────────────────────────────
def log(msg: str):
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{timestamp}] {msg}"
    try:
        print(line)
    except UnicodeEncodeError:
        print(line.encode("ascii", errors="replace").decode("ascii"))
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


# ── state ────────────────────────────────────────────
def load_state() -> dict:
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {
        "current_index": 0,
        "total_processed": 0,
        "total_ok": 0,
        "total_suspect": 0,
        "total_fixes": 0,
        "results": [],
    }


def save_state(state: dict):
    tmp = STATE_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
    os.replace(tmp, STATE_FILE)


# ── git helpers ───────────────────────────────────────
def check_git_has_changes() -> bool:
    result = subprocess.run(
        ["git", "status", "--porcelain", "scorer/"],
        capture_output=True, text=True,
        encoding="utf-8", errors="replace", cwd=os.getcwd(),
    )
    return bool(result.stdout.strip())


def _force_kill_process(proc: subprocess.Popen):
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
    lock_file = os.path.join(os.getcwd(), ".git", "index.lock")
    if os.path.exists(lock_file):
        try:
            os.remove(lock_file)
        except Exception as e:
            log(f"  [COMMIT] Cannot remove lock: {e}")
            return False

    add_result = subprocess.run(
        ["git", "add", "scorer/"], capture_output=True, text=True,
        encoding="utf-8", errors="replace", cwd=os.getcwd()
    )
    if add_result.returncode != 0:
        log(f"  [COMMIT] git add failed: {add_result.stderr.strip()[:200]}")
        return False

    staged = subprocess.run(
        ["git", "diff", "--cached", "--name-only"], capture_output=True, text=True,
        encoding="utf-8", errors="replace", cwd=os.getcwd()
    )
    staged_files = [l.strip() for l in staged.stdout.strip().split("\n") if l.strip()]
    if not staged_files:
        log("  [COMMIT] Nothing staged, skipping.")
        return False
    log(f"  [COMMIT] Staged: {staged_files}")

    msg = f"fix(framework): card {card_id} scoring reasonableness (attempt {attempt})"
    result = subprocess.run(
        ["git", "commit", "-m", msg], capture_output=True, text=True,
        encoding="utf-8", errors="replace", cwd=os.getcwd()
    )
    if result.returncode == 0:
        log(f"  [COMMIT] OK: {msg}")
        return True
    else:
        log(f"  [COMMIT] Failed: {result.stdout.strip()[:300]} | {result.stderr.strip()[:300]}")
        return False


# ── pi subprocess launcher ────────────────────────────
def run_pi_instance(task_prompt: str, pi_path: str = "pi") -> dict:
    log(f"  [SPAWN] Starting pi instance for framework fix...")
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
            return {"output": "", "error": str(e)}

        output_lines: list[str] = []
        agent_ended_ev = threading.Event()
        reader_error_ref = [None]
        response_received_ref = [False]
        tool_calls_detected_ref = [False]

        def reader_thread():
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
                        if ev_type in ("tool_call_start", "tool_use"):
                            tool_calls_detected_ref[0] = True
                    except json.JSONDecodeError:
                        pass
            except Exception as e:
                reader_error_ref[0] = e
            finally:
                agent_ended_ev.set()

        rt = threading.Thread(target=reader_thread, daemon=True)
        rt.start()

        finished = agent_ended_ev.wait(timeout=PI_TIMEOUT)
        if not finished:
            elapsed = time.time() - start_time
            log(f"  [WARN] Timeout ({PI_TIMEOUT}s), killing...")
            _force_kill_process(proc)

        try:
            proc.stdin.close()
        except Exception:
            pass

        try:
            proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            _force_kill_process(proc)

        try:
            stderr_output = proc.stderr.read()
        except Exception:
            stderr_output = ""

        full_output = "".join(output_lines)
        elapsed_total = time.time() - start_time

        # Extract text response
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

        # Save output
        output_dir = "framework_review_outputs"
        os.makedirs(output_dir, exist_ok=True)
        output_file = os.path.join(output_dir, f"framework_fix_{int(time.time())}.txt")
        with open(output_file, "w", encoding="utf-8") as f:
            f.write(f"=== PI Framework Fix Instance ===\n")
            f.write(f"Elapsed: {elapsed_total:.0f}s\n")
            f.write(f"Response ({len(text_response)} chars):\n{text_response[:5000]}\n")
            f.write("-" * 60 + "\n")
            f.write(f"Full output (truncated):\n{full_output[:20000]}")

        log(f"  [INFO] Instance done in {elapsed_total:.0f}s, "
            f"tool_calls={tool_calls_detected_ref[0]}, "
            f"response={len(text_response)} chars")

        has_code_changes = check_git_has_changes()
        return {
            "output": full_output[:3000],
            "text_response": text_response[:2000],
            "stderr": str(stderr_output)[:1000] if stderr_output else "",
            "agent_ended": finished and not reader_error_ref[0],
            "tool_calls_detected": tool_calls_detected_ref[0],
            "code_changes": has_code_changes,
            "error": None,
        }

    except FileNotFoundError:
        return {"output": "", "text_response": "", "error": "pi command not found."}
    except Exception as e:
        return {"output": "", "text_response": "", "error": str(e)}


# ── card scoring ──────────────────────────────────────
def compute_icp_for_card(card_id: int) -> tuple:
    """返回 (ok: bool, icp_value: float|None, info: dict|None)
    info 包含效果详情和可能的问题标签
    """
    from database.card_db import CardDatabase
    from parser.text_parser import segment_card
    from scoring.icp import calculate_icp

    db = CardDatabase(CDB_PATH, STRINGS_PATH)
    card = db.get_card(card_id)
    if card is None:
        return False, None, {"error": f"Card {card_id} not found"}

    card_name = card.name or f"ID_{card_id}"
    effect_text = card.effect_text or ""

    # Parse
    try:
        card.effects = segment_card(card)
    except Exception as e:
        return False, None, {"error": f"Parse failed: {type(e).__name__}: {str(e)[:200]}"}

    # Basic stats
    num_effects = len(card.effects)
    total_atoms = sum(len(e.atoms) for e in card.effects)
    atom_types = set()
    for e in card.effects:
        for a in e.atoms:
            atom_types.add(a.type)

    # Calculate ICP
    try:
        icp_val = calculate_icp(card, deck=[card])
    except Exception as e:
        return False, None, {"error": f"ICP calc failed: {type(e).__name__}: {str(e)[:200]}"}

    info = {
        "card_id": card_id,
        "card_name": card_name,
        "card_type": card.card_type_name,
        "monster_type": card.monster_type.name if card.monster_type else "-",
        "atk": card.atk,
        "def_value": card.def_value,
        "level": card.level,
        "num_effects": num_effects,
        "total_atoms": total_atoms,
        "atom_types": sorted(atom_types),
        "icp": icp_val,
        "effect_text_preview": effect_text[:500],
    }

    # Also capture per-effect breakdown
    effects_info = []
    for e in card.effects:
        effects_info.append({
            "id": e.id,
            "trigger": e.trigger_condition.name if e.trigger_condition else "?",
            "num_atoms": len(e.atoms),
            "atom_types": [a.type for a in e.atoms],
            "atom_values": [a.base_value for a in e.atoms],
            "freq": e.frequency_restriction.name if e.frequency_restriction else "?",
        })
    info["effects"] = effects_info

    return True, icp_val, info


# ── reasonableness checks ─────────────────────────────
# 这些是"合理性质疑"的启发式规则，不是绝对的对错判断
# 每条规则返回 (label, severity, description) 或 None

def check_icp_reasonableness(info: dict) -> list[dict]:
    """对一张卡做合理性检查，返回问题列表。
    空列表 = 评分合理（或至少无明显疑点）。
    """
    issues = []
    icp = info["icp"]
    num_effects = info["num_effects"]
    total_atoms = info["total_atoms"]
    atom_types = set(info.get("atom_types", []))
    card_type = info["card_type"]
    monster_type = info.get("monster_type", "-")
    atk = info.get("atk") or 0
    effects = info.get("effects", [])

    # ── Rule 1: ICP=10 天花板效应 ──
    # ICP=10 意味着"完美卡片"，极少卡应该达到
    # 如果一张中等效果数的卡就达到10，说明分值上限太低
    if icp >= 10.0 and num_effects <= 4:
        issues.append({
            "rule": "ICP_CEILING",
            "severity": "high",
            "desc": (f"ICP={icp} (capped) with only {num_effects} effects and {total_atoms} atoms. "
                     f"This card may be overrated — ICP scale or base values may need recalibration. "
                     f"Card type={card_type}/{monster_type}, ATK={atk}. "
                     f"Atom types present: {sorted(atom_types)}. "
                     f"If this card is not actually a game-defining powerhouse, scores are inflated."),
        })

    # ── Rule 2: 装备/永续魔法·陷阱没有"场存成本"折扣 ──
    # 需要保持在场上才能生效的卡应当有折扣（占用魔陷区 + 易被去除）
    is_field_dependent_spell_trap = (
        card_type in ("SPELL", "TRAP") and
        any(t in atom_types for t in ("BATTLE_DESTROY_IMMUNE", "EFFECT_DESTROY_IMMUNE",
                                        "TARGET_IMMUNE", "ATK_GAIN", "DEF_GAIN",
                                        "DESTROY_SUBSTITUTE", "COUNTER_PLACE",
                                        "PASSIVE")) and
        "NEGATE" not in str(atom_types)  # 反击陷阱等不在此列
    )
    if is_field_dependent_spell_trap and icp >= 8.0:
        issues.append({
            "rule": "FIELD_DEPENDENT_NO_DISCOUNT",
            "severity": "medium",
            "desc": (f"ICP={icp} for {card_type} with field-dependent effects "
                     f"({sorted(atom_types)}). "
                     f"Continuous/Equip S/T should have a 'field presence cost' discount "
                     f"(zone occupation + vulnerability to S/T removal). "
                     f"Current ICP may overrate cards that need to survive on field."),
        })

    # ── Rule 3: 单次使用卡(魔陷)评分过高 ──
    # 通常魔法/陷阱只能使用1次，8+ 的ICP意味着它比大多数额外卡组怪兽更强
    is_one_shot = card_type in ("SPELL", "TRAP")
    if is_one_shot and icp >= 8.5:
        issues.append({
            "rule": "ONE_SHOT_OVERRATED",
            "severity": "medium",
            "desc": (f"ICP={icp} for a one-shot {card_type}. "
                     f"Spell/Trap cards can only be used once per copy. "
                     f"An ICP of {icp} implies this single-use card is more valuable "
                     f"than most Extra Deck boss monsters. The scoring model may be "
                     f"overvaluing removal/negation base values relative to summoning."),
        })

    # ── Rule 4: 低攻/低星/无效果怪兽评分过高 ──
    # 无效果怪兽不应有高ICP（除非身板极其超标）
    if num_effects == 0 and icp >= 5.0:
        issues.append({
            "rule": "VANILLA_OVERRATED",
            "severity": "high",
            "desc": (f"ICP={icp} for a card with ZERO effects. "
                     f"Normal monsters should max out around ICP=3-4 for top-tier stats. "
                     f"ICP={icp} suggests body stat value is inflated."),
        })

    # ── Rule 5: 效果多但ICP极低（可能漏算价值） ──
    if num_effects >= 2 and total_atoms >= 3 and icp <= 1.0:
        issues.append({
            "rule": "UNDERRATED",
            "severity": "high",
            "desc": (f"ICP={icp} for card with {num_effects} effects and {total_atoms} atoms. "
                     f"Atom types: {sorted(atom_types)}. "
                     f"This card may be severely underrated. Possible causes: "
                     f"(a) atoms extracted but base_values too low, "
                     f"(b) quality/source multipliers excessively penalizing, "
                     f"(c) timing_window or frequency constraints too aggressive, "
                     f"(d) costs excessively penalizing value."),
        })

    # ── Rule 6: 多去除效果叠加没有边际递减 ──
    removal_types = {"DESTROY", "DESTROY_MASS", "BANISH", "BANISH_FACEDOWN",
                     "BOUNCE", "BOUNCE_MASS", "SPIN", "SEND_TO_GY", "TRIBUTE",
                     "NEGATE_EFFECT_AND_DESTROY", "NEGATE_ACTIVATION_AND_DESTROY"}
    has_removal = bool(atom_types & removal_types)
    has_negation = any(t.startswith("NEGATE") for t in atom_types)
    # 同时有去除+无效+保护的卡，价值不应线性叠加
    has_protection = bool(atom_types & {"BATTLE_DESTROY_IMMUNE", "EFFECT_DESTROY_IMMUNE",
                                         "TARGET_IMMUNE", "UNAFFECTED_BY_EFFECTS",
                                         "DESTROY_SUBSTITUTE"})
    if has_removal and has_negation and has_protection and icp >= 9.0:
        issues.append({
            "rule": "EFFECT_STACKING_NO_DIMINISHING",
            "severity": "high",
            "desc": (f"ICP={icp} with {num_effects} effects covering removal+negation+protection "
                     f"({sorted(atom_types)}). Multiple powerful effect types should have "
                     f"diminishing returns — a card that does everything isn't 3x better "
                     f"than a card that does one thing well. "
                     f"The ICP formula may be summing effects linearly without "
                     f"diminishing returns for stacking."),
        })

    # ── Rule 7: PASSIVE光环 + 自身享受双重计算 ──
    # 如果卡有 BATTLE_DESTROY_IMMUNE + BATTLE_DESTROY_IMMUNE_AURA
    # 且卡自身属于该种族/字段，可能双重计入了保护价值
    has_aura = any(t.endswith("_AURA") for t in atom_types)
    has_self_prot = bool(atom_types & {"BATTLE_DESTROY_IMMUNE", "EFFECT_DESTROY_IMMUNE",
                                        "TARGET_IMMUNE"})
    if has_aura and has_self_prot:
        issues.append({
            "rule": "AURA_SELF_DOUBLECOUNT",
            "severity": "low",
            "desc": (f"Card has both protection aura and self-protection atoms "
                     f"({sorted(atom_types)}). If this card belongs to the same "
                     f"archetype/scope as its aura, the aura already covers itself — "
                     f"self-protection may be double-counted."),
        })

    # ── Rule 8: 统计异常 — ICP远高于同类卡 ──
    # 不在此函数判断（需要跨卡统计），见批量分析部分

    return issues


# ── build pi fix prompt ───────────────────────────────
BUILTIN_FRAMEWORK_FIX_GUIDE = """You are fixing a Yu-Gi-Oh! card scoring framework (Python).

The framework scores cards 0-10 based on their effects (removal, search, summon, protection, etc.).
The problem: a specific card got an ICP score that is clearly unreasonable despite successful parsing.

Your job: find and fix the FRAMEWORK-LEVEL issue (not parser code) that causes this mis-scoring.

Key files to examine:
- scorer/probability_tables.py — base values, multipliers, frequency tables, ICP_SCALE_FACTOR
- scorer/registry/atom_catalog.py — atom base values (ATOM_BASE_VALUES)
- scorer/scoring/icp.py — ICP calculation logic, effect aggregation, cost penalties
- scorer/scoring/mat.py — matchup scoring
- scorer/scoring/syn.py — synergy scoring

Common framework issues to consider:
1. ICP_SCALE_FACTOR too high → too many cards capped at 10
2. Base values for removal/negation too high (DESTROY_MASS=3.5, NEGATE_ACTIVATION_AND_DESTROY=4.0)
3. Multiple effects summed linearly without diminishing returns
4. Equip/Continuous S/T not discounted for "field presence cost"
5. Spell Speed multipliers too generous (SS2=1.3, SS3=1.5)
6. PASSIVE aura effects double-counting (card gets both self-protection + aura)
7. TIMING_WINDOW values too lenient for certain triggers
8. FREQUENCY multipliers too high (NO_RESTRICTION=2.0)
9. Quality multipliers (ARCHETYPE=0.65) not penalizing narrow scope enough
10. Source location multipliers (DECK=1.6) overvaluing deck access
11. One-shot spells/traps missing "single use" discount
12. Cost penalties too mild for significant costs

RULES:
- Make MINIMAL, targeted changes — adjust a value or add a discount, don't rewrite whole files
- Prefer adjusting existing multipliers/values over adding complex new logic
- If the issue affects many cards, fix it generically (e.g. reduce ICP_SCALE_FACTOR)
- If the issue is card-specific, add a conditional discount (e.g. equip spell detection)
- After fixing, reply ONLY: "FIXED: <brief description>"
- DO NOT modify .md files. DO NOT run git commands."""


def build_framework_fix_prompt(card_info: dict, issues: list[dict]) -> str:
    """Build a prompt for pi to fix a framework-level scoring issue."""
    issues_text = "\n\n".join(
        f"### Issue {i+1}: [{iss['rule']}] severity={iss['severity']}\n{iss['desc']}"
        for i, iss in enumerate(issues)
    )

    card_summary = f"""
Card under review:
- ID: {card_info['card_id']}
- Name: {card_info['card_name']}
- Type: {card_info['card_type']}/{card_info.get('monster_type', '-')}
- ATK: {card_info.get('atk')} / DEF: {card_info.get('def_value')} / Level: {card_info.get('level')}
- ICP Score: {card_info['icp']}
- Effects: {card_info['num_effects']} (total atoms: {card_info['total_atoms']})
- Atom types: {card_info.get('atom_types', [])}
- Effect text (abridged): {card_info.get('effect_text_preview', '')[:300]}
"""

    per_effect = "\n".join(
        f"  E{eff['id']}: trigger={eff['trigger']}, atoms={eff['num_atoms']} "
        f"({eff['atom_types']}), values={eff['atom_values']}, freq={eff['freq']}"
        for eff in card_info.get("effects", [])
    )

    return f"""{BUILTIN_FRAMEWORK_FIX_GUIDE}

{card_summary}

Per-effect breakdown:
{per_effect}

DETECTED ISSUES:
{issues_text}

Please analyze the framework code and fix the root cause of the unreasonable ICP score."""
# Note: prompt continued in the variable — it's complete here


# ── module reload ─────────────────────────────────────
def reload_all_scorer_modules():
    scorer_modules = sorted(
        [name for name in sys.modules
         if name.startswith(('scorer.', 'parser.', 'scoring.', 'database.',
                             'model.', 'registry.', 'context.', 'synergy.'))
         and not name.startswith('scorer.scoring')],
        key=lambda n: (n.count('.'), len(n)), reverse=True
    )
    for mod_name in scorer_modules:
        try:
            importlib.reload(sys.modules[mod_name])
        except Exception:
            pass


# ── batch statistical analysis ────────────────────────
@dataclass
class BatchStats:
    """运行时的批量统计，用于跨卡对比异常检测"""
    icp_values: list[float] = field(default_factory=list)
    card_types: dict[str, int] = field(default_factory=dict)
    # 按卡类型分组的ICP值
    icp_by_type: dict[str, list[float]] = field(default_factory=dict)
    # 按效果数分组的ICP值
    icp_by_effect_count: dict[int, list[float]] = field(default_factory=dict)
    # ICP分布直方图 (0-1, 1-2, ..., 9-10)
    icp_histogram: list[int] = field(default_factory=lambda: [0] * 10)
    processed_count: int = 0


def compute_batch_stats(all_infos: list[dict]) -> BatchStats:
    """从已处理的卡信息中计算批量统计"""
    stats = BatchStats()
    for info in all_infos:
        icp = info.get("icp", 0)
        stats.icp_values.append(icp)
        stats.processed_count += 1

        ct = info.get("card_type", "?")
        stats.card_types[ct] = stats.card_types.get(ct, 0) + 1
        if ct not in stats.icp_by_type:
            stats.icp_by_type[ct] = []
        stats.icp_by_type[ct].append(icp)

        ne = info.get("num_effects", 0)
        if ne not in stats.icp_by_effect_count:
            stats.icp_by_effect_count[ne] = []
        stats.icp_by_effect_count[ne].append(icp)

        bucket = min(int(icp), 9)
        stats.icp_histogram[bucket] += 1

    return stats


def detect_statistical_anomalies(info: dict, stats: BatchStats, all_infos: list[dict]) -> list[dict]:
    """基于批量统计的异常检测"""
    issues = []
    icp = info["icp"]
    card_type = info["card_type"]

    if stats.processed_count < 50:
        return issues  # 样本不够，不做统计检测

    # 1. ICP > 均值 + 2*标准差 → 异常偏高
    if len(stats.icp_values) >= 30:
        mean = sum(stats.icp_values) / len(stats.icp_values)
        variance = sum((v - mean) ** 2 for v in stats.icp_values) / len(stats.icp_values)
        std = variance ** 0.5
        if std > 0 and icp > mean + 2.5 * std:
            issues.append({
                "rule": "STAT_OUTLIER_HIGH",
                "severity": "high",
                "desc": (f"ICP={icp} is {icp - mean:.1f} above mean ({mean:.1f}±{std:.1f}), "
                         f">2.5σ anomaly. This card's score is statistically extreme."),
            })
        num_effects = info.get("num_effects", 0)
        if std > 0 and icp > 0 and icp < mean - 2.0 * std and num_effects >= 1:
            issues.append({
                "rule": "STAT_OUTLIER_LOW",
                "severity": "medium",
                "desc": (f"ICP={icp} is {mean - icp:.1f} below mean ({mean:.1f}±{std:.1f}). "
                         f"Effect card with unusually low score."),
            })

    # 2. 同类型卡对比
    type_values = stats.icp_by_type.get(card_type, [])
    if len(type_values) >= 20:
        t_mean = sum(type_values) / len(type_values)
        t_var = sum((v - t_mean) ** 2 for v in type_values) / len(type_values)
        t_std = t_var ** 0.5
        if t_std > 0 and icp > t_mean + 3.0 * t_std:
            issues.append({
                "rule": "STAT_OUTLIER_TYPE_HIGH",
                "severity": "high",
                "desc": (f"ICP={icp} is {icp - t_mean:.1f} above {card_type} mean ({t_mean:.1f}±{t_std:.1f})."),
            })

    return issues


# ── main ──────────────────────────────────────────────
def get_all_card_ids() -> list[int]:
    conn = sqlite3.connect(CDB_PATH)
    cursor = conn.execute("SELECT id FROM datas ORDER BY id")
    ids = [row[0] for row in cursor.fetchall()]
    conn.close()
    return ids


def main():
    import argparse
    parser = argparse.ArgumentParser(description="Framework-level ICP reasonableness review")
    parser.add_argument("--start", type=int, default=None, help="Start from card index")
    parser.add_argument("--dry-run", action="store_true", help="Only detect issues, don't fix")
    parser.add_argument("--max-fix", type=int, default=MAX_FIX_RETRIES, help="Max fix attempts per card")
    parser.add_argument("--sample", type=int, default=None, help="Only process first N cards (for testing)")
    parser.add_argument("--min-severity", choices=["low", "medium", "high"], default="medium",
                        help="Minimum severity to trigger fix")
    args = parser.parse_args()

    log("=" * 60)
    log("Auto pi framework review started")
    log(f"Database: {CDB_PATH}")
    log(f"Dry run: {args.dry_run}, Min severity: {args.min_severity}")
    log("=" * 60)

    # Check pi
    pi_path = shutil.which("pi.cmd") or shutil.which("pi")
    if not pi_path and not args.dry_run:
        log("[ERROR] pi command not found.")
        sys.exit(1)
    if pi_path:
        log(f"[OK] pi found at: {pi_path}")

    # Check git
    if not os.path.exists(".git") and not args.dry_run:
        log("[ERROR] Not a git repository.")
        sys.exit(1)

    # Load card IDs
    log("Loading card IDs...")
    all_ids = get_all_card_ids()
    total_cards = len(all_ids)
    log(f"[OK] Found {total_cards} cards")

    if args.sample:
        all_ids = all_ids[:args.sample]
        total_cards = len(all_ids)
        log(f"[SAMPLE] Limited to first {total_cards} cards")

    # Load state
    state = load_state()
    idx = state.get("current_index", 0) if args.start is None else args.start
    log(f"[START] Resume from index={idx} (card #{idx+1}/{total_cards})")
    log(f"  Processed: {state['total_processed']}, OK: {state['total_ok']}, "
        f"Suspect: {state['total_suspect']}, Fixes: {state['total_fixes']}")

    # Pre-import scorer modules
    import scorer.scoring.icp as icp_mod
    import scorer.parser.text_parser as parser_mod

    # Batch stats (updated every 50 cards)
    batch_stats = BatchStats()
    all_infos_for_stats: list[dict] = []

    severity_rank = {"low": 0, "medium": 1, "high": 2}
    min_sev = severity_rank[args.min_severity]

    while idx < total_cards:
        card_id = all_ids[idx]
        log(f"\n{'-' * 50}")
        log(f"[CARD {idx+1}/{total_cards}] ID={card_id} "
            f"({(idx+1)/total_cards*100:.1f}%)")

        success = False
        icp_value = None
        card_info = None

        for attempt in range(args.max_fix + 1):
            if attempt > 0:
                log(f"  [RETRY] Attempt {attempt}/{args.max_fix}")

            success, icp_value, card_info = compute_icp_for_card(card_id)

            if not success:
                log(f"  [SKIP] Card {card_id} failed to parse/score: {card_info.get('error', 'unknown')}")
                # Don't try to fix parse errors — that's auto_pi_card_review.py's job
                state["total_processed"] += 1
                break

            # Run reasonableness checks
            heuristic_issues = check_icp_reasonableness(card_info)
            stat_issues = detect_statistical_anomalies(card_info, batch_stats, all_infos_for_stats)
            all_issues = heuristic_issues + stat_issues

            # Filter by severity
            actionable_issues = [
                iss for iss in all_issues
                if severity_rank.get(iss["severity"], 0) >= min_sev
            ]

            if not actionable_issues:
                log(f"  [OK] ICP={icp_value} — no issues detected")
                state["total_ok"] += 1
                break

            # Log issues found
            for iss in actionable_issues:
                log(f"  [ISSUE] [{iss['rule']}] ({iss['severity']}): {iss['desc'][:200]}")

            if args.dry_run:
                log(f"  [DRYRUN] Would fix, but --dry-run is set")
                state["total_suspect"] += 1
                break

            if attempt >= args.max_fix:
                log(f"  [GIVEUP] Max retries ({args.max_fix}) reached")
                state["total_suspect"] += 1
                break

            # Build fix prompt
            task_prompt = build_framework_fix_prompt(card_info, actionable_issues)
            log(f"  [PI] Asking pi to fix framework issues...")

            # Run pi
            result = run_pi_instance(task_prompt, pi_path)
            state["total_fixes"] += 1

            if result["error"]:
                log(f"  [PI-ERROR] {result['error']}")
                time.sleep(10)
                continue

            has_code_changes = result.get("code_changes", False)
            had_tool_calls = result.get("tool_calls_detected", False)
            log(f"  [PI-DONE] agent_ended={result['agent_ended']}, "
                f"code_changes={has_code_changes}, tool_calls={had_tool_calls}")

            if has_code_changes or had_tool_calls:
                if has_code_changes:
                    ok = commit_changes(card_id, attempt)
                    if not ok:
                        log(f"  [WARN] Commit failed, but changes exist — reloading anyway.")
                try:
                    reload_all_scorer_modules()
                except Exception as reload_err:
                    log(f"  [WARN] Module reload failed: {reload_err}")
            else:
                log(f"  [PI] No code changes made by pi. If issues persist, may need manual review.")
                # If pi didn't change anything but issues remain, don't loop forever
                if attempt >= 1:
                    state["total_suspect"] += 1
                    break

            time.sleep(3)

        if success and card_info:
            # Update batch stats
            all_infos_for_stats.append(card_info)
            if len(all_infos_for_stats) % 50 == 0:
                batch_stats = compute_batch_stats(all_infos_for_stats)
                log(f"  [STATS] Processed {batch_stats.processed_count} cards, "
                    f"mean ICP={sum(batch_stats.icp_values)/len(batch_stats.icp_values):.2f}, "
                    f"histogram: {batch_stats.icp_histogram}")

            state["total_processed"] += 1
            state["results"].append({
                "card_id": card_id,
                "icp": icp_value,
                "ok": len(actionable_issues) == 0 if 'actionable_issues' in dir() else True,
            })

        # Trim results
        if len(state["results"]) > 2000:
            state["results"] = state["results"][-2000:]

        idx += 1
        state["current_index"] = idx
        save_state(state)
        time.sleep(0.3)

    # Final report
    log(f"\n{'=' * 60}")
    log(f"[DONE] All cards processed!")
    log(f"  Total processed: {state['total_processed']}")
    log(f"  OK (reasonable): {state['total_ok']}")
    log(f"  Suspect: {state['total_suspect']}")
    log(f"  Total pi fixes: {state['total_fixes']}")

    if all_infos_for_stats:
        final_stats = compute_batch_stats(all_infos_for_stats)
        log(f"\n  Final stats ({final_stats.processed_count} cards):")
        mean_icp = sum(final_stats.icp_values) / len(final_stats.icp_values) if final_stats.icp_values else 0
        log(f"    Mean ICP: {mean_icp:.2f}")
        log(f"    ICP histogram (0-1,1-2,...,9-10): {final_stats.icp_histogram}")
        log(f"    Cards by type: {final_stats.card_types}")
        for ct, vals in final_stats.icp_by_type.items():
            if len(vals) >= 5:
                ct_mean = sum(vals) / len(vals)
                log(f"    {ct}: mean ICP={ct_mean:.2f} (n={len(vals)})")

    log("=" * 60)
    save_state(state)


if __name__ == "__main__":
    main()
