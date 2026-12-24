"""Audit tables and checks for R23 acceptance."""
import json

from . import eval_helpers as EH
from . import paths

R23A = paths.ROOT / "experiments/circular_v2/r23_results/acceptance"

CONFLICTS = {
    9396662: {
        "source": "user_provided_card_evaluation",
        "corrected_present": ["starter_any", "extender_any"],
        "corrected_absent": [],
        "reason": "R23 仅给补点且排除动点；用户定义镜魔师为劣质动点/优质展开件，"
                  "正常召唤→Link-1→送墓检索反例需计入。",
    },
    92895501: {
        "source": "user_provided_card_evaluation",
        "corrected_present": ["auxiliary"],
        "corrected_absent": ["extender_any", "starter_direct"],
        "reason": "R23 标为 extender_post；用户判定为辅助卡，不自动转补点。",
    },
    32807846: {
        "source": "user_provided_definition",
        "corrected_present": ["starter_indirect", "search_access"],
        "corrected_absent": ["starter_direct"],
        "reason": "用户定义间接动点；检索战士族动点不自行建立展开，R23 误标直接动点。",
    },
    85106525: {
        "source": "user_provided_definition",
        "corrected_present": ["starter_any", "extender_any"],
        "corrected_absent": ["starter_direct"],
        "reason": "R23 仅测 hero 无合法目标环境；在炎族环境可检索蛇眼动点，"
                  "应识别动补一体，原测试不足以否定。",
    },
}


def _has(roles, cat):
    if cat == "auxiliary":
        return "support" in roles or "utility" in roles
    if cat == "plus_earner":
        return "plus_earner" in roles or "random_gain" in roles
    if cat == "brick_in_hand":
        return "brick_in_hand" in roles or "hand_brick" in roles
    if cat == "utility":
        return "utility" in roles or "support" in roles
    return EH.has_role(roles, cat)


def _check(roles, present, absent):
    miss = [c for c in present if not _has(roles, c)]
    extra = [c for c in absent if _has(roles, c)]
    return {"passed": not miss and not extra, "missing": miss,
            "unexpected": extra}


def _load(name):
    return json.loads((R23A / name).read_text(encoding="utf-8"))


def _r231_user_rows():
    p = paths.OUT / "acceptance_r231_results.json"
    if not p.exists():
        return []
    return json.loads(p.read_text(encoding="utf-8")).get("user") or []


def _engine_map():
    p = paths.OUT / "engine_validation_r231.json"
    if not p.exists():
        return {}
    d = json.loads(p.read_text(encoding="utf-8"))
    return {str(r.get("card")): bool((r.get("verification") or {}).get(
        "verified")) for r in d.get("probes") or ()}
