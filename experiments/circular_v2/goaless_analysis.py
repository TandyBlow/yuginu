"""Post-hoc grouping, Pareto analysis, and removal comparison helpers."""
import json

from .goaless_options import DIRECTION_KEYS
from .resource_model import DIRECTIONS, INFO_KEYS, realized_features
from .state_key import canon_snap

TACTIC_KEYS = ("hand_codes", "field_codes", "szone_codes", "grave_codes",
               "removed_codes", "overlay_codes", "activated", "normal_summon_available",
               "lp", "restrictions", "hand_count", "field_monsters", "field_links",
               "szone_count", "overlay_material_count", "restriction_count",
               "opponent_hand_lost", "opponent_field_lost", "negated_effects",
               "distinct_cards_accessed", "draw_count", "search_count", "revive_count",
               "extra_summon_count", "hand_summon_count", "activation_count")


def board_sig_from_snap(snap):
    if snap is None:
        return None
    return json.dumps(canon_snap(snap), sort_keys=True, ensure_ascii=True)


def board_sig(term):
    return board_sig_from_snap(term.get("snapshot"))


def board_groups(terminals):
    groups = {}
    for t in terminals:
        if not t.get("features"):
            continue
        sig = board_sig(t)
        if sig is None:
            sig = "features:" + json.dumps(t["features"], sort_keys=True)
        cur = groups.get(sig)
        if cur is None or t["depth"] < cur["depth"]:
            groups[sig] = t
    return groups


def _vec(features):
    return tuple(features[k] * DIRECTIONS[k] for k in DIRECTION_KEYS)


def dominates(a_vec, b_vec):
    return all(x >= y for x, y in zip(a_vec, b_vec)) and any(
        x > y for x, y in zip(a_vec, b_vec))


def pareto(items, keys=DIRECTION_KEYS):
    vecs = [tuple(it["features"][k] * DIRECTIONS[k] for k in keys) for it in items]
    frontier, dominated = [], []
    for i in range(len(items)):
        dom = None
        for j in range(len(items)):
            if i != j and dominates(vecs[j], vecs[i]):
                dom = j
                break
        (dominated if dom is not None else frontier).append(i)
    return {"frontier_indices": frontier, "dominated_indices": dominated,
            "frontier": [items[i] for i in frontier],
            "dominated": [items[i] for i in dominated],
            "frontier_size": len(frontier), "total": len(items)}


def tactic_signature(t):
    f = t["features"]
    return tuple(json.dumps(f.get(k), sort_keys=True, ensure_ascii=True) for k in TACTIC_KEYS)


def feature_ranges(items, keys=DIRECTION_KEYS + INFO_KEYS):
    out = {}
    for k in keys:
        vals = [it["features"][k] for it in items if it.get("features")]
        if vals:
            out[k] = {"min": min(vals), "max": max(vals), "values": sorted(set(vals))}
    return out


def interference_summary(items):
    def any_pos(key):
        return sum(1 for it in items if it.get("features") and it["features"][key] > 0)
    return {
        "boards_with_opponent_hand_loss": any_pos("opponent_hand_lost"),
        "boards_with_opponent_field_loss": any_pos("opponent_field_lost"),
        "boards_with_negated_effects": any_pos("negated_effects"),
        "max_opponent_hand_lost": max((it["features"]["opponent_hand_lost"] for it in items if it.get("features")), default=0),
        "max_opponent_field_lost": max((it["features"]["opponent_field_lost"] for it in items if it.get("features")), default=0),
        "max_negated_effects": max((it["features"]["negated_effects"] for it in items if it.get("features")), default=0),
    }


def select_representatives(frontier, limit=8):
    picks, seen = [], set()

    def add(t):
        if t is None:
            return
        sig = board_sig(t)
        if sig not in seen:
            seen.add(sig)
            picks.append(t)

    def best(key):
        cand = [t for t in frontier if t.get("features")]
        return max(cand, key=lambda t: (t["features"][key], t["depth"])) if cand else None

    for key in ("field_monsters", "field_links", "hand_count", "distinct_cards_accessed",
                "overlay_material_count", "opponent_hand_lost", "opponent_field_lost",
                "negated_effects", "szone_count", "normal_summon_available"):
        add(best(key))
        if len(picks) >= limit:
            break
    add(min((t for t in frontier if t.get("features")),
            key=lambda t: (t["features"]["restriction_count"], t["depth"]), default=None))
    return picks[:limit]


def summarize_removal(terminals, base_terminals=None):
    boards = list(board_groups(terminals).values())
    tact = {tactic_signature(t) for t in boards}
    out = {"boards": len(boards), "tactic_signatures": len(tact),
           "feature_ranges": feature_ranges(boards),
           "interference": interference_summary(boards)}
    if base_terminals is not None:
        base_boards = list(board_groups(base_terminals).values())
        base_tact = {tactic_signature(t) for t in base_boards}
        out["tactics_missing_vs_base"] = len(base_tact - tact)
        out["tactics_new_vs_base"] = len(tact - base_tact)
    return out
