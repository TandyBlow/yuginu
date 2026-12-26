"""Audit artificial value judgements, budgets and ordering constants (P2)."""
import ast
import pathlib
import re

from experiments.circular_v2.r25101 import paths as P
from experiments.circular_v2.r25101 import formal_patch as FP

VALUE_PATTERNS = {
    "useful_score": "人工卡片价值分",
    "state_score": "人工状态分（场上/墓地/手牌加权）",
    "route_yield": "手工终场等级",
    "capability_signature": "能力签名去重",
    "target_cap": "候选截断",
    "search_cap": "检索候选截断",
    "dump_cap": "送墓候选截断",
    "summon_cap": "特召候选截断",
    "fusion_target_cap": "融合目标截断",
    "fusion_result_cap": "融合结果截断",
    "combo_cap": "素材组合截断",
    "extra_link_cap": "连接目标截断",
    "per_branch_cap": "每分支预算",
    "frontier_cap": "前沿保留上限",
    "max_expansions": "展开预算",
    "time_limit": "时间预算",
    "beam": "beam 截断",
    "core_relevance": "同系列优先分",
    "gy_actions": "墓地动作排序偏好",
    "normal_summonable": "可通召标记",
    "best_provider": "提供者排序分",
    "priority": "优先级",
    "rank": "排名/阶级",
    "setcase": "系列优先级",
}

BUDGET_KEYS = {"target_cap", "search_cap", "dump_cap", "summon_cap",
               "fusion_target_cap", "fusion_result_cap", "combo_cap",
               "extra_link_cap", "move_result_cap", "move_branch_cap",
               "cost_option_cap", "cost_choice_cap", "time_limit"}

HISTORICAL_MODULES = [
    ("r2510", "*.py"), ("r251", "cards.py"), ("r251", "filters.py"),
    ("r251", "filter_parse.py"), ("r251", "procedures.py"),
    ("r251", "procedure_v2.py"), ("r251", "filter_scan.py"),
    ("r22", "card_meta.py"), ("r255", "semantics.py"),
    ("r255", "engine_prompts.py"), ("r259", "engine_play.py"),
    ("r259", "engine_choose.py"), ("r259", "engine_checks.py"),
    ("r259", "engine_pending.py"), ("r252", "engine_exec.py"),
    ("r252", "prompt_match.py"), ("r12", "v2_ast.py"),
]


def source_files(base=None):
    base = pathlib.Path(base or P.V2)
    out = []
    for pkg, pat in HISTORICAL_MODULES:
        for p in sorted((base / pkg).glob(pat)):
            out.append(p)
    return out


def _unparse(node):
    try:
        return ast.unparse(node)
    except Exception:
        return ""


def audit_file(path):
    text = path.read_text(encoding="utf-8", errors="ignore")
    tree = ast.parse(text)
    hits = []
    for fn in [n for n in ast.walk(tree)
               if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]:
        body = _unparse(fn)
        for kw, desc in VALUE_PATTERNS.items():
            if kw in fn.name or kw in body:
                nums = sorted({n.value for n in ast.walk(fn)
                               if isinstance(n, ast.Constant) and
                               isinstance(n.value, (int, float)) and
                               not isinstance(n.value, bool)})
                hits.append({
                    "file": path.name, "function": fn.name,
                    "line": fn.lineno, "keyword": kw, "category": desc,
                    "constants": nums[:20],
                    "calls_sorted": "sorted(" in body or ".sort(" in body,
                })
                break
    # module-level constants / assignments with value-pattern names
    for n in tree.body:
        if isinstance(n, ast.Assign):
            names = [_unparse(t) for t in n.targets]
            for nm in names:
                for kw, desc in VALUE_PATTERNS.items():
                    if kw in nm:
                        hits.append({
                            "file": path.name, "function": "<module:%s>" % nm,
                            "line": n.lineno, "keyword": kw,
                            "category": desc, "constants": [],
                            "calls_sorted": False})
                        break
    return hits


def classify(hits):
    out = []
    for h in hits:
        kw = h["keyword"]
        if kw in BUDGET_KEYS:
            cls = "4_search_budget"
        elif kw in ("useful_score", "state_score", "route_yield",
                    "core_relevance", "best_provider", "gy_actions",
                    "capability_signature", "priority", "rank"):
            cls = "1_human_card_value"
        elif kw in ("normal_summonable",):
            cls = "2_rule_value"
        else:
            cls = "5_order_only"
        h = dict(h)
        h["class"] = cls
        out.append(h)
    return out


def formal_removed_items():
    return {
        "useful_score": "formal_patch sets to 0 and bypasses candidate_targets",
        "candidate_signature_dedup": "bypassed: enumerate_targets keeps all",
        "target_search_dump_summon_caps": "set to 10**9 in formal_opts",
        "fusion_combo_extra_link_caps": "set to 10**9 in formal_opts",
        "apply_moves_16_caps": "formal_apply.apply_moves_full has no cap",
        "pick_from_zone_gy_pref": "formal_patch installs cid-order picker",
        "state_score_beam_order": "formal_search uses fair round-robin and "
                                  "resource-lexicographic ordering only",
    }


def run():
    rows = []
    for p in source_files():
        rows.extend(classify(audit_file(p)))
    counts = {}
    for r in rows:
        counts[r["class"]] = counts.get(r["class"], 0) + 1
    return {"n_files": len(source_files()), "n_findings": len(rows),
            "counts": counts, "findings": rows,
            "formal_removed": formal_removed_items(),
            "formal_caps": FP.FORMAL_CAPS}


def main(argv=None):
    P.utf8_stdio()
    res = run()
    P.write_json("heuristic_audit.json", res)
    print("files=%d findings=%d counts=%s" % (
        res["n_files"], res["n_findings"], res["counts"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
