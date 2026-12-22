"""Counterfactual effect blocks for the nine-card experiment.

These are experiment configurations, not evaluator rules.  Each block names
registered engine-effect metadata (handler/description/code/type/range).
"""

CIRC = 36521307
SIGMA = 27182739
DIA = 17946349
FACT = 87804365
DAL = 85692042
HEAT = 61245672
LAP = 88021907

BLOCKS = {
    "circular_activate": [{"owner_code": CIRC, "desc": CIRC * 16 + 0}],
    "circular_search": [{"owner_code": CIRC, "desc": CIRC * 16 + 1}],
    "sigma_grave_ss": [{"owner_code": SIGMA, "desc": 0, "code": 0, "type": 74}],
    "alembertian_search": [
        {"owner_code": DAL, "desc": DAL * 16 + i} for i in range(3)
    ],
    "alembertian_tribute_ss": [{"owner_code": DAL, "desc": DAL * 16 + 3}],
    "heatsoul_draw": [{"owner_code": HEAT, "desc": HEAT * 16 + 0}],
    "superfactorial_activate": [{"owner_code": FACT, "desc": 0, "code": 1002, "type": 26}],
    "laplacian_send": [{"owner_code": LAP, "desc": LAP * 16 + 4}],
    "diameter_granted_negate": [{"desc_owner_code": DIA, "desc_index": 1}],
}

ACTION_BLOCKS = {
    "circular_activate_action": [{"kind": "activate_desc", "desc": CIRC * 16 + 0}],
    "heatsoul_draw_action": [{"kind": "activate_desc", "desc": HEAT * 16 + 0}],
    "all_special_summon_action": [{"kind": "special_summon"}],
    "normal_summon_action": [{"kind": "normal_summon"}],
}


def with_block(spec, name):
    out = dict(spec)
    out["block_effects"] = list(BLOCKS[name])
    return out


def with_action_block(spec, name):
    out = dict(spec)
    out["blocked_actions"] = list(ACTION_BLOCKS[name])
    return out
