"""Explainable state heuristic built from public state and V2 features."""
from . import goals as G
from . import v2_features as VF
from .heuristic_util import (choice_utility, grave_utility, material_utility,
                             target_utility)


def field_atk(obs, player):
    return G._field_attack(obs, player)


def hand_features_bonus(obs, player, ctx):
    total, names = 0.0, []
    seen = {}
    for code in G._own_hand_unseen(obs, player):
        f = VF.features(code)
        w = 0.0
        if f["search"] and seen.get("search", 0) < 2:
            w += 120.0
            seen["search"] = seen.get("search", 0) + 1
        if f["draw"] and seen.get("draw", 0) < 2:
            w += 60.0
            seen["draw"] = seen.get("draw", 0) + 1
        if f["special_summon"] and seen.get("ss", 0) < 3:
            w += 40.0
            seen["ss"] = seen.get("ss", 0) + 1
        if w:
            total += w
            names.append((code, round(w)))
    return total, names


def gy_bonus(obs, player):
    total, names = 0.0, []
    for c in obs["zones"][str(player)].get("grave", []):
        code = c.get("code", 0)
        if not code:
            continue
        f = VF.features(code)
        if f["special_summon"] or f["revive"]:
            m = VF.meta(code)
            total += 0.25 * m["atk_eff"]
            names.append(code)
    return total, names


def board_resource_bonus(obs, player):
    """Value own face-up SZONE cards whose V2 provisions enable plays."""
    total, names = 0.0, []
    seen = {}
    for c in obs["zones"][str(player)].get("szone", []):
        code = c.get("code", 0)
        if not code or c.get("disabled"):
            continue
        if not (c.get("position", 1) & 0x5):
            continue
        f = VF.features(code)
        w = 0.0
        if (f["special_summon"] or f["revive"]) and seen.get("ss", 0) < 2:
            w += 60.0
            seen["ss"] = seen.get("ss", 0) + 1
        if f["search"] and seen.get("search", 0) < 2:
            w += 40.0
            seen["search"] = seen.get("search", 0) + 1
        if f["draw"] and seen.get("draw", 0) < 2:
            w += 30.0
            seen["draw"] = seen.get("draw", 0) + 1
        if f["place_field"] and seen.get("place", 0) < 2:
            w += 20.0
            seen["place"] = seen.get("place", 0) + 1
        if f["negate"] and seen.get("neg", 0) < 2:
            w += 20.0
            seen["neg"] = seen.get("neg", 0) + 1
        if w:
            total += w
            names.append((code, round(w)))
    return total, names


def restriction_penalty(obs, player):
    r = (obs.get("restrictions") or {}).get(str(player), {})
    pen = 0.0
    tags = []
    for key, w in (("cannot_ss", 150.0), ("cannot_summon", 250.0),
                   ("cannot_activate", 250.0)):
        if r.get(key):
            pen += w
            tags.append(key)
    return pen, tags


def score_state(obs, player, ctx=None, depth=0):
    """Higher is better. Every term is exposed for explanations."""
    if obs is None:
        return {"utility": 0.0, "terms": {}, "reason": "no snapshot"}
    atk, attackers = field_atk(obs, player)
    all_atk = G.field_all_atk(obs, player)
    opp_lp = int(obs["lp"][1 - player])
    hand_atk, hand_bodies = G.hand_summon_potential(obs, player)
    deck_feats = getattr(ctx, "own_deck", None) if ctx is not None else None
    extra_atk, extra_code = G.extra_potential(obs, player, deck_feats)
    extra_g, _ = G.extra_gain(obs, player, deck_feats)
    res_bonus, res_names = hand_features_bonus(obs, player, ctx)
    board_b, board_names = board_resource_bonus(obs, player)
    gy_b, gy_names = gy_bonus(obs, player)
    pen, pen_tags = restriction_penalty(obs, player)
    goals = G.evaluate_goals(obs, player, ctx)
    primary = goals["primary"]
    potential = 0.95 * all_atk + 0.2 * hand_atk + 0.5 * extra_g
    utility = potential + res_bonus + board_b + gy_b - pen - 0.05 * depth
    if primary["verified"]:
        utility += 1e6
    elif primary["can_finish_optimistic"]:
        utility += 500.0
    terms = {
        "field_atk": atk, "field_all_atk": all_atk,
        "field_attackers": attackers,
        "hand_atk": hand_atk, "hand_bodies": hand_bodies,
        "extra_atk": extra_atk, "extra_code": extra_code,
        "extra_gain": extra_g,
        "hand_resource_bonus": round(res_bonus, 1),
        "hand_resource_cards": [n[0] for n in res_names],
        "board_resource_bonus": round(board_b, 1),
        "board_resource_cards": [n[0] for n in board_names],
        "gy_bonus": round(gy_b, 1), "gy_codes": gy_names,
        "restriction_penalty": round(pen, 1),
        "restriction_tags": pen_tags,
        "opp_lp": opp_lp, "hand_size": len(G._own_hand_unseen(obs, player)),
        "depth_penalty": round(0.05 * depth, 2),
    }
    reason = (f"all_atk={all_atk} atk={atk} hand_atk={hand_atk} "
              f"extra_gain={extra_g} res={res_bonus:.0f} "
              f"board={board_b:.0f} pen={pen:.0f}")
    return {"utility": round(utility, 2), "terms": terms, "reason": reason,
            "goals": goals}


def score_baseline(obs, player, depth=0):
    """Ablation A: no V2 features, only engine-visible field ATK/hand size."""
    if obs is None:
        return {"utility": 0.0, "terms": {}, "reason": "no snapshot"}
    atk, attackers = field_atk(obs, player)
    hand = len(G._own_hand_unseen(obs, player))
    u = atk + 60.0 * hand - 0.05 * depth
    return {"utility": round(u, 2),
            "terms": {"field_atk": atk, "hand_size": hand},
            "reason": f"baseline field_atk={atk} hand={hand}"}


