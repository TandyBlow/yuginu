"""Route optimizer per-experiment predicates and summaries."""
from experiments.circular_v2.r25101 import route_model as RO


def _exp_ok(exp, rec, orig, orig_rv):
    preds = RO.route_predicates(rec)
    rv = RO.route_resources(rec)
    if exp == "A":
        return "field:2463794" in preds
    if exp == "B":
        return "summoned:28803166" in preds and (
            "effect:60764609:e3" in preds or "grave:60764609" in preds or
            "field:60764609" in preds)
    if exp == "C":
        return "field:49867899" in preds or "summoned:49867899" in preds
    if exp == "D":
        return "field:28143384" in preds
    if exp == "E":
        return "hand:71593652" in preds
    if exp == "F":
        return not rv.get("normal_used")
    if exp == "G":
        return int(rv.get("opening_slots") or 0) <= 1
    if exp == "H":
        return (not rv.get("normal_used")) and \
            int(rv.get("opening_slots") or 0) <= 1
    if exp == "I":
        return int(rv.get("deck_component_cards") or 0) < \
            int(orig_rv.get("deck_component_cards") or 0)
    if exp == "J":
        return int(rv.get("extra_component_distinct") or 0) < \
            int(orig_rv.get("extra_component_distinct") or 0)
    if exp == "K":
        op = RO.route_predicates(orig)
        return op.issubset(preds) and preds != op
    return False


def _summary(rec, orig, orig_rv):
    cmp = RO.compare_routes(orig, rec)
    return {
        "route_id": rec.get("route_id"),
        "experiment": rec.get("experiment"),
        "status": rec.get("status"),
        "opening_slots": RO.route_resources(rec).get("opening_slots"),
        "normal_used": RO.route_resources(rec).get("normal_used"),
        "resources": RO.route_resources(rec),
        "axes_better": cmp["axes_better"], "axes_worse": cmp["axes_worse"],
        "strict_dominates_original": cmp["dominates"],
        "equivalence": cmp["equivalence"],
        "caps_gained": cmp["caps_gained"], "caps_lost": cmp["caps_lost"],
        "steps": rec.get("steps"), "narration": rec.get("narration"),
        "final_zones": rec.get("final_zones"),
        "opening_requirements": rec.get("opening_requirements"),
    }


def _goal_desc(exp):
    return {
        "A": "保留镇魂棺在场", "B": "保留红泪已召唤且锻冶师可用",
        "C": "保留大圣棺已召唤", "D": "保留大气吸收者已召唤",
        "E": "保留天国之乱在手", "F": "禁止通常召唤",
        "G": "禁止额外起手卡", "H": "同时禁止通常召唤与额外起手卡",
        "I": "减少主卡组组件", "J": "减少额外卡组组件",
        "K": "保留原有全部能力并新增至少一项能力",
    }.get(exp, exp)
