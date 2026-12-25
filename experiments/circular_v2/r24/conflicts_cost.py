"""Conflict detectors: locks, hand costs, shared cost/retained cards, order."""
from experiments.circular_v2.r23 import identity as ID

from . import transition as TR
from .conflicts_base import (ID_KEYS, act_key, ae, conflict, hand_pool,
                             match)


def lock_conflicts(specs, starters):
    out = []
    for a, s in starters:
        for lk in (a.get("eff") or {}).get("locks") or ():
            kind = lk.get("kind")
            if kind in ("cannot_special_summon", "no_extra"):
                bad = [x for x in specs
                       if x[0].get("type") == "extra_summon"
                       or any(p.get("kind") in ("self_summon", "summon",
                                                "extra_monster_on_field")
                              for p in x[1]["production"])]
                if bad:
                    out.append(conflict(
                        "extra_deck_restriction_conflict", [],
                        [ae(a, s)] + [ae(x[0], x[1]) for x in bad[:4]],
                        {"lock": kind}, reorder=True, alt=None,
                        genuine=(a.get("type") != "extra_summon"),
                        evidence={"lock": kind}))
                break
    for a, s in specs:
        for lk in (a.get("eff") or {}).get("locks") or ():
            kind = str(lk.get("kind") or "")
            if kind in ("attribute", "race", "attr_race", "only_attribute",
                        "only_race"):
                out.append(conflict(
                    "attribute_race_lock_conflict", [], [ae(a, s)],
                    {"lock": kind, "lock_info": lk},
                    reorder=True, alt=None, genuine=False))
    return out


def _costs(state, specs):
    cons = []
    for a, s in specs:
        src_zone = s.get("zone")
        for c in s["costs"]:
            k = c.get("kind")
            z = c.get("zones") or []
            if k in ("consume_zone", "cost_any") and (
                    "hand" in z or (not z and src_zone == "hand")):
                cons.append((a, s, c))
            elif k == "consume_self" and (
                    "hand" in z or (not z and src_zone == "hand")):
                cons.append((a, s, c))
        eff = a.get("eff") or {}
        for sup in eff.get("supplies") or ():
            if sup.get("kind") == "send_to_grave" and "hand" in (
                    sup.get("zones") or ()):
                cons.append((a, s, {
                    "kind": "send_to_grave", "filter": sup.get("filter") or {},
                    "min_count": int(sup.get("count") or 1),
                    "zones": ["hand"], "from": "supply"}))
    return cons


def _specific(c):
    f = c.get("filter") or {}
    return any(f.get(k) for k in ID_KEYS)


def cost_conflicts(state, specs):
    out = []
    cons = _costs(state, specs)
    for a, s, c in cons:
        f = c.get("filter") or {}
        mc = int(c.get("min_count") or c.get("count") or 1)
        uid = a.get("inst_uid")
        if c.get("kind") == "consume_zone" and not c.get("exclude_self"):
            uid = None
        pool = hand_pool(state, uid)
        matched = [x for x in pool if match(x.get("cid"), f)]
        if len(matched) < mc:
            ctype = ("specific_identity_cost_insufficiency" if _specific(c)
                     else "insufficient_hand_cost")
            out.append(conflict(
                ctype, [{"uid": x["uid"], "cid": x["cid"]} for x in state.hand],
                [ae(a, s)], {"filter": f, "need": mc,
                             "matching_hand": len(matched)},
                reorder=False, alt=None, genuine=True,
                evidence={"kind": c.get("kind")}))
    if len(cons) >= 2:
        demand = sum(int(c.get("min_count") or 1) for _, _, c in cons)
        if demand > len(state.hand):
            out.append(conflict(
                "insufficient_hand_cost", [],
                [ae(a, s) for a, s, _ in cons],
                {"demand": demand, "hand_cards": len(state.hand)},
                reorder=False, alt=None, genuine=True))
    for a, s, c in cons:
        f = c.get("filter") or {}
        uid = a.get("inst_uid")
        if c.get("kind") == "consume_zone" and c.get("exclude_self"):
            uid = None
        for x in hand_pool(state, uid):
            if not match(x.get("cid"), f):
                continue
            for a2, s2 in specs:
                if a2 is a:
                    continue
                for r in s2["requirements"]:
                    if r.get("filter") and match(x.get("cid"), r["filter"]):
                        out.append(conflict(
                            "same_card_as_cost_and_retained_resource",
                            [{"uid": x["uid"], "cid": x["cid"],
                              "name": ID.name(x["cid"])}],
                            [ae(a, s), ae(a2, s2)],
                            {"uid": x["uid"], "cost_of": ae(a, s),
                             "needed_by": ae(a2, s2)},
                            reorder=True, alt=None, genuine=False))
                if a2.get("inst_uid") == x["uid"] and a2.get("type") in (
                        "activate", "trigger", "normal_summon"):
                    out.append(conflict(
                        "same_card_as_cost_and_retained_resource",
                        [{"uid": x["uid"], "cid": x["cid"],
                          "name": ID.name(x["cid"])}],
                        [ae(a, s), ae(a2, s2)], {"uid": x["uid"]},
                        reorder=True, alt=None, genuine=False))
    return out


def order_conflicts(state, specs, sv):
    out = []
    pick = [(a, act_key(a)) for a, _ in specs
            if a.get("type") in ("normal_summon", "activate", "trigger",
                                 "extra_summon", "set_trap",
                                 "activate_place")][:10]
    for i in range(len(pick)):
        for j in range(i + 1, len(pick)):
            a1, k1 = pick[i]
            a2, k2 = pick[j]
            s1 = TR.step(state, a1, cap=1)
            s2 = TR.step(state, a2, cap=1)
            if not s1 or not s2:
                continue
            ab = k2 in {act_key(x) for x in sv._expand(s1[0]["state"])}
            ba = k1 in {act_key(x) for x in sv._expand(s2[0]["state"])}
            if ab != ba:
                first, second = (a1, a2) if ab else (a2, a1)
                out.append(conflict(
                    "activation_order_conflict", [ae(first), ae(second)],
                    [ae(first), ae(second)],
                    {"must_precede": ae(first), "blocked": ae(second)},
                    reorder=True, alt=None, genuine=False,
                    evidence={"a_then_b": ab, "b_then_a": ba,
                              "reverse_also_legal": False}))
    return out
