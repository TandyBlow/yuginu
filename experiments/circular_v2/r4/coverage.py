"""Distinct representations and coverage metrics (never used for pruning)."""
import json

from ..goaless_options import DIRECTION_KEYS
from ..state_key import canon_snap

ZONES_NOT_DECK = ("hand", "mzone", "szone", "grave", "removed", "extra")


def _freeze(v):
    if isinstance(v, dict):
        return tuple(sorted((k, _freeze(x)) for k, x in v.items()))
    if isinstance(v, (list, tuple)):
        return tuple(_freeze(x) for x in v)
    return v


def visible_board_key(snap):
    if snap is None:
        return None
    return json.dumps(canon_snap(snap), sort_keys=True, ensure_ascii=True)


def resource_vector(features):
    if not features:
        return None
    return tuple(features.get(k) for k in DIRECTION_KEYS)


def card_combination(snap, self_player=0):
    if snap is None:
        return None
    z = snap["zones"][str(self_player)]
    codes = []
    for name in ZONES_NOT_DECK:
        for c in z[name]:
            codes.append((name, c["code"]))
            if name == "mzone":
                codes.extend(("overlay", o["code"]) for o in c["overlays"])
    return tuple(sorted(codes))


def effect_set(features):
    if not features:
        return None
    return tuple(sorted(tuple(x) for x in (features.get("activated") or ())))


def summon_result(snap, self_player=0):
    if snap is None:
        return None
    zone = snap["zones"][str(self_player)]
    monsters = tuple(sorted((c["code"], tuple(sorted(o["code"] for o in c["overlays"])))
                            for c in zone["mzone"]))
    return monsters


def continuation_set(term):
    labels = []
    for label in term.get("available_actions") or ():
        parts = label.split(":")
        if parts[0] in ("select", "unselect_pick"):
            labels.append((parts[0], tuple(sorted(p.split("@")[0] for p in parts[1].split(",")))))
        elif parts[0] in ("place", "position"):
            labels.append((parts[0], parts[1] if len(parts) > 1 else ""))
        elif parts[0] in ("activate", "chain"):
            code = next((p for p in parts if p.startswith("c") and p[1:].isdigit()), "")
            desc = next((p for p in parts if p.startswith("d") and p[1:].isdigit()), "")
            labels.append((parts[0], code, desc, tuple(
                sorted(r.get("code", "") for r in term.get("cards", ())))))
        else:
            labels.append((label,))
    return tuple(sorted(set(labels)))


def tactic_key(term):
    """Post-hoc tactic equivalence: effect set + card zones ignoring sequences."""
    snap = term.get("snapshot")
    if snap is None:
        return None
    card_sets = {}
    for p in ("0", "1"):
        zone = snap["zones"][p]
        card_sets[p] = tuple(sorted(
            (name, c["code"]) for name in ZONES_NOT_DECK for c in zone[name]))
    return json.dumps({
        "effects": effect_set(term.get("features")),
        "cards": card_sets,
        "normal_summon": snap.get("normal_summon_activity"),
        "lp": snap.get("lp"),
        "restrictions": snap.get("restrictions"),
    }, sort_keys=True, ensure_ascii=True)


def summarize_terminals(terminals, stats=None, self_player=0):
    boards, vectors, cards, effects, summons, conts, tactics, states = (
        set(), set(), set(), set(), set(), set(), set(), set())
    for t in terminals:
        snap = t.get("snapshot")
        if snap is not None:
            boards.add(visible_board_key(snap))
            cards.add(card_combination(snap, self_player))
            summons.add(summon_result(snap, self_player))
            tactics.add(tactic_key(t))
        vectors.add(resource_vector(t.get("features")))
        effects.add(effect_set(t.get("features")))
        conts.add(continuation_set(t))
        if t.get("state_hash"):
            states.add(t["state_hash"])
    out = {
        "raw_terminals": len(terminals),
        "distinct_state_hashes": len(states),
        "distinct_visible_boards": len(boards),
        "distinct_resource_vectors": len(vectors),
        "distinct_card_combinations": len(cards),
        "distinct_effect_sets": len(effects),
        "distinct_summon_results": len(summons),
        "distinct_continuation_sets": len(conts),
        "distinct_tactic_representatives": len(tactics),
    }
    if stats:
        out["nodes"] = stats.get("nodes_explored", 0)
        out["decisions"] = stats.get("decisions", 0)
        out["pruned_duplicate_states"] = stats.get("pruned_duplicate_states", 0)
        n = max(1, stats.get("decisions", 0))
        out["duplicate_state_ratio"] = round(
            stats.get("pruned_duplicate_states", 0) / n, 4)
    return out


def classify_continuation_groups(terminals, self_player=0):
    """Group terminals by tactic key for post-hoc reporting only."""
    groups = {}
    for t in terminals:
        key = tactic_key(t)
        if key is not None:
            groups.setdefault(key, []).append(t)
    return groups
