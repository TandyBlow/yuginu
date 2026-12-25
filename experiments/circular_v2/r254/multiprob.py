"""Exact copy-vector probabilities (F5) and two-tactic pair probabilities."""
from collections import Counter
from math import comb

from experiments.circular_v2.r253 import prob as P3, tactic as T3
from . import paths as P

FF = 38339996
FIGHTER = 64612053
FILLER = 89631139


def _ff_base(deck):
    main = [int(x) for x in deck["main"]]
    base = [x for x in main if x not in (FF, FIGHTER)]
    return base


def _ff_hand_dist(x1, x2, deck_size=40, hand_size=5):
    other = deck_size - x1 - x2
    denom = comb(deck_size, hand_size)
    rows = []
    for k1 in range(0, min(x1, hand_size) + 1):
        for k2 in range(0, min(x2, hand_size - k1) + 1):
            k3 = hand_size - k1 - k2
            if k3 < 0 or k3 > other:
                continue
            w = comb(x1, k1) * comb(x2, k2) * comb(other, k3)
            rows.append((k1, k2, k3, w))
    return rows, denom


def _ff_metrics(rows, denom, x1, x2):
    def s(pred):
        return sum(w for k1, k2, _k3, w in rows if pred(k1, k2))
    d = float(denom)
    p_ff = s(lambda k1, k2: k1 >= 1)
    p_fh = s(lambda k1, k2: k2 >= 1)
    p_deck_target = s(lambda k1, k2: x2 - k2 >= 1)
    p_legal = s(lambda k1, k2: k1 >= 1 and x2 - k2 >= 1)
    p_trap_no_target = s(lambda k1, k2: k1 >= 1 and x2 - k2 < 1)
    p_fh_all_in_hand = s(lambda k1, k2: k2 >= 1 and x2 - k2 < 1)
    p_dup = s(lambda k1, k2: k1 >= 2)
    p_self_line = s(lambda k1, k2: k1 >= 1 and k2 >= 1)
    p_field_any = s(lambda k1, k2: (k1 >= 1 and x2 - k2 >= 1)
                    or (k1 >= 1 and k2 >= 1))
    p_fire_resource = s(lambda k1, k2: k1 + k2 >= 1)
    p_fire_plus_trap_legal = s(lambda k1, k2: k1 >= 1 and x2 - k2 >= 1)
    out = {
        "x_ff": x1, "x_fighter": x2,
        "deck_ff": x1, "deck_fighter": x2, "deck_filler": 4 - x1 - x2,
        "denominator": denom,
        "P_ff_in_hand": p_ff / d,
        "P_fighter_in_hand": p_fh / d,
        "P_deck_target_present": p_deck_target / d,
        "P_handtrap_legal": p_legal / d,
        "P_handtrap_held_but_no_deck_target": p_trap_no_target / d,
        "P_handtrap_realization_given_held": (
            p_legal / p_ff if p_ff else None),
        "P_fighter_all_copies_in_hand": p_fh_all_in_hand / d,
        "P_duplicate_handtrap": p_dup / d,
        "P_self_line_ff_normal_plus_fighter_hand": p_self_line / d,
        "P_field_value_possible": p_field_any / d,
        "P_fire_resource_in_hand": p_fire_resource / d,
        "hold_vs_realize": {
            "handtrap_line_hold": p_legal / d,
            "handtrap_line_realize_requires_opp_monster_effect": True,
            "self_line_hold": p_self_line / d,
            "self_line_realize_requires_normal_summon": True,
        },
        "draw_condition": {
            "requires_fighter_on_field": True,
            "requires_opponent_add_to_hand_except_draw": True,
            "P_fighter_on_field_possible": p_field_any / d,
            "P_draw_given_p_ext": {
                str(pe): (p_field_any / d) * pe
                for pe in (0.0, 0.25, 0.5, 0.75, 1.0)
            },
            "note": "p_ext = opponent add-to-hand event rate; unknown left "
                    "unknown; engine verifies conditional draw=2/discard=1.",
        },
    }
    return out


def ff_copy_table(deck, max_ff=3, max_fighter=3, deck_size=40,
                  hand_size=5):
    base_full = _ff_base(deck)
    need_base = deck_size - (max_ff + max_fighter)
    if len(base_full) < need_base:
        raise ValueError("deck base too small for requested copy range")
    base = base_full[:need_base]
    dropped = base_full[need_base:]
    rows = []
    for x1 in range(0, max_ff + 1):
        for x2 in range(0, max_fighter + 1):
            fill = deck_size - len(base) - x1 - x2
            if fill < 0:
                continue
            dist, denom = _ff_hand_dist(x1, x2, deck_size, hand_size)
            row = _ff_metrics(dist, denom, x1, x2)
            row["base_cards"] = len(base)
            row["filler_copies"] = fill
            rows.append(row)
    return {"cards": {"ff": FF, "fighter": FIGHTER, "filler": FILLER},
            "deck_size": deck_size, "hand_size": hand_size,
            "base_cards": len(base), "base_dropped_for_16_vectors": dropped,
            "vectors": rows}


def pair_probabilities(deck_c, extra_c, tac_a, tac_b, hand_size=5):
    """Exact 5-card probabilities over class-compressed hand multisets."""
    deck_c = Counter({int(k): int(v) for k, v in deck_c.items() if int(v) > 0})
    extra_c = Counter({int(k): int(v) for k, v in (extra_c or {}).items()})
    total = sum(deck_c.values())
    denom = comb(total, hand_size)
    classes, _pre = P3.build_classes(deck_c, [tac_a, tac_b])
    counts_vec = [c["count"] for c in classes]
    hands = P3.enumerate_hands(classes, hand_size)

    def slots(t, zone):
        out = []
        for s in t.get(zone) or ():
            mask = tuple(bool(T3.slot_matches(s, cl["cids"][0]))
                         for cl in classes)
            out.append(mask)
        return out

    def extra_ok(t):
        return all(extra_c.get(int(s["cid"]), 0) >= 1
                   for s in t.get("E") or ())

    ok_a = not T3._state_ok(tac_a, None) and extra_ok(tac_a)
    ok_b = not T3._state_ok(tac_b, None) and extra_ok(tac_b)
    HA, DA = slots(tac_a, "H"), slots(tac_a, "D")
    HB, DB = slots(tac_b, "H"), slots(tac_b, "D")
    acc = {"A": 0, "B": 0, "or": 0, "both_selectable": 0,
           "both_joint": 0}
    for h, w in hands:
        r = tuple(counts_vec[i] - h[i] for i in range(len(classes)))
        fa = ok_a and P3.alloc(HA, h) and P3.alloc(DA, r)
        fb = ok_b and P3.alloc(HB, h) and P3.alloc(DB, r)
        if fa:
            acc["A"] += w
        if fb:
            acc["B"] += w
        if fa or fb:
            acc["or"] += w
        if fa and fb:
            acc["both_selectable"] += w
        joint = ok_a and ok_b and P3.alloc(HA + HB, h) and \
            P3.alloc(DA + DB, r)
        if joint:
            acc["both_joint"] += w
    out = {
        "deck_size": total, "hand_size": hand_size, "denominator": denom,
        "n_classes": len(classes), "n_multisets": len(hands),
        "P_A": acc["A"] / denom if denom else 0.0,
        "P_B": acc["B"] / denom if denom else 0.0,
        "P_A_or_B": acc["or"] / denom if denom else 0.0,
        "P_A_and_B_selectable": acc["both_selectable"] / denom if denom
        else 0.0,
        "P_A_and_B_joint": acc["both_joint"] / denom if denom else 0.0,
        "weights": acc,
        "note": "selectable = both individually feasible (may share cards); "
                "joint = disjoint allocation of hand and deck slots.",
    }
    return out


def ff_copy_report(deck_path):
    deck = P.read_ydk(deck_path)
    return ff_copy_table(deck)
