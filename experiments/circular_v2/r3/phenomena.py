"""Post-hoc phenomenon checks over goal-less search results."""
from .nine_blocks import CIRC, SIGMA, DIA, FACT, DAL, HEAT, LAP

PHENOMENA = (
    "circular_mill_sigma_and_self_summon",
    "sigma_grave_revive",
    "circular_search_mathmech_st",
    "alembertian_search",
    "preserve_normal_summon",
    "heatsoul_pay_lp_draw",
    "superfactorial_opponent_turn",
    "laplacian_reduce_opponent",
    "diameter_granted_negate",
)


def _acts(f):
    return {tuple(x) for x in (f.get("activated") or ())}


def _has_code(f, key, code):
    return code in (f.get(key) or ())


def check_terminal(row):
    f = row.get("features") or {}
    acts = _acts(f)
    hit = set()
    if f.get("mill_count", 0) > 0 and any(a[0] == CIRC for a in acts):
        hit.add("circular_mill_sigma_and_self_summon")
    if f.get("revive_count", 0) > 0 and (any(a[0] == SIGMA for a in acts)
                                         or _has_code(f, "field_codes", SIGMA)):
        hit.add("sigma_grave_revive")
    if (f.get("search_count", 0) > 0 and any(a[0] == CIRC and a[2] == 1 for a in acts)):
        hit.add("circular_search_mathmech_st")
    if any(a[1] == DAL and a[2] in (0, 1, 2) for a in acts):
        hit.add("alembertian_search")
    if (f.get("normal_summon_available") == 1
            and f.get("field_monsters", 0) > 0):
        hit.add("preserve_normal_summon")
    if f.get("draw_count", 0) > 0 and f.get("lp_cost", 0) > 0 and any(a[0] == HEAT for a in acts):
        hit.add("heatsoul_pay_lp_draw")
    if any(a[0] == FACT for a in acts) and row.get("turn", 0) >= 2:
        hit.add("superfactorial_opponent_turn")
    if ((f.get("opponent_hand_lost", 0) > 0 or f.get("opponent_field_lost", 0) > 0)
            and (any(a[0] == LAP for a in acts) or _has_code(f, "field_codes", LAP))):
        hit.add("laplacian_reduce_opponent")
    if any(a[1] == DIA and a[2] == 1 for a in acts) or f.get("negated_effects", 0) > 0:
        hit.add("diameter_granted_negate")
    return hit


def scan_phenomena(term_rows, max_examples=3):
    out = {k: {"count": 0, "examples": []} for k in PHENOMENA}
    for row in term_rows:
        for name in check_terminal(row):
            bucket = out[name]
            bucket["count"] += 1
            bucket["examples"].append({
                "state_hash": row.get("state_hash"), "depth": row.get("depth"),
                "prefix_len": row.get("prefix_len"), "value": row.get("value"),
                "turn": row.get("turn"),
            })
            bucket["examples"].sort(key=lambda e: (e.get("prefix_len") or 10**9,
                                                   e.get("depth") or 10**9))
            del bucket["examples"][max_examples:]
    return out
