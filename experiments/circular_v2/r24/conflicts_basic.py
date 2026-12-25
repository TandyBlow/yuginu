"""Conflict detectors: summon slots, HOPT, targets, zones, field condition."""
from experiments.circular_v2.r23 import identity as ID
from experiments.circular_v2.r231 import patches
from experiments.circular_v2.r231.patch_locks import _normal_slots

from . import resources as RS
from .conflicts_base import (ae, conflict, consumes_ns, hand_pool,
                             supply_targets)


def _productions(a, s):
    prods = list(s["production"])
    if s["type"] == "normal_summon":
        try:
            cs = patches._semantics(int(a.get("cid") or 0))
        except Exception:
            cs = {}
        for e in cs.get("effects") or ():
            if e.get("trigger_like") and "SUMMON_SUCCESS" in (
                    e.get("trigger_events") or ()):
                for sup in e.get("supplies") or ():
                    prods.append(RS.supply_resource(sup))
    return prods


def slot_conflicts(state, starters):
    out = []
    ns = [(a, s) for a, s in starters if consumes_ns(s)]
    free = _normal_slots(state) + int(state.extra_normal)
    alts = [(a, s) for a, s in starters if not consumes_ns(s)]
    if len(ns) >= 2:
        out.append(conflict(
            "normal_summon_contention", [], [ae(a, s) for a, s in ns],
            {"normal_slots": _normal_slots(state),
             "extra_normal": int(state.extra_normal), "capacity": free},
            reorder=False, alt=(ae(alts[0][0], alts[0][1]) if alts else None),
            genuine=len(ns) > free,
            evidence={"ns_starters": len(ns), "non_ns_starters": len(alts)}))
    if len(ns) > free:
        out.append(conflict(
            "extra_normal_contention", [], [ae(a, s) for a, s in ns],
            {"normal_slots": _normal_slots(state),
             "extra_normal": int(state.extra_normal)},
            reorder=False, alt=None, genuine=True,
            evidence={"demand": len(ns), "supply": free}))
    return out


def hopt_conflicts(specs):
    out, groups = [], {}
    for a, s in specs:
        if s["type"] in ("activate", "trigger"):
            hk = (a.get("eff") or {}).get("hopt_key")
            if hk:
                groups.setdefault(hk, []).append((a, s))
    for hk, grp in groups.items():
        if len(grp) >= 2:
            out.append(conflict(
                "hopt_contention", [], [ae(a, s) for a, s in grp],
                {"hopt_key": str(hk), "uses": len(grp), "capacity": 1},
                reorder=False, alt=None, genuine=True,
                evidence={"distinct_cids": sorted(
                    {a.get("cid") for a, _ in grp})}))
    return out


def target_conflicts(state, specs, starters):
    out = []
    search = [(a, s, p) for a, s in starters
              for p in _productions(a, s)
              if p.get("kind") in ("search", "to_hand") and p.get("filter")
              and (not p.get("zones") or "deck" in p.get("zones")
                   or "hand" in p.get("zones"))]
    ss_deck = [(a, s, p) for a, s in starters
               for p in _productions(a, s)
               if p.get("kind") == "summon"
               and "deck" in (p.get("zones") or ())]
    for ctype, items in (("deck_search_target_exhaustion", search),
                         ("deck_ss_target_exhaustion", ss_deck)):
        for a, s, p in items:
            c = supply_targets(state, p)
            if c < 1:
                out.append(conflict(
                    ctype, [], [ae(a, s)],
                    {"filter": p.get("filter"), "deck_candidates": 0},
                    reorder=False, alt=None, genuine=True,
                    evidence={"missing_target": True}))
        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                a1, s1, p1 = items[i]
                a2, s2, p2 = items[j]
                c1, c2 = supply_targets(state, p1), supply_targets(state, p2)
                if min(c1, c2) < 2:
                    out.append(conflict(
                        ctype, [], [ae(a1, s1), ae(a2, s2)],
                        {"targets_a": c1, "targets_b": c2},
                        reorder=False, alt=None, genuine=True,
                        evidence={"pairs": True}))
    grave_needs = [(a, s) for a, s in specs
                   if any(c.get("kind") in ("consume_zone", "cost_any",
                                            "target_zone")
                          and "grave" in (c.get("zones") or ())
                          for c in s["costs"] + s["requirements"])]
    grave_cards = [x for x in state.grave if x.get("cid", 0) > 0]
    if len(grave_needs) >= 2 and len(grave_needs) > len(grave_cards):
        out.append(conflict(
            "grave_target_contention", [], [ae(a, s) for a, s in grave_needs],
            {"needs": len(grave_needs), "grave_cards": len(grave_cards)},
            reorder=False, alt=None, genuine=True,
            evidence={"grave": [x.get("cid") for x in grave_cards][:8]}))
    return out


def board_conflicts(state, specs, starters):
    out = []
    ex = [(a, s) for a, s in specs if s["type"] == "extra_summon"]
    by_cid = {}
    for a, s in ex:
        by_cid.setdefault(int(a.get("cid") or 0), []).append((a, s))
    for cid, grp in by_cid.items():
        if len(grp) >= 2 and int(state.extra.get(cid, 0)) < len(grp):
            out.append(conflict(
                "extra_deck_monster_contention", [],
                [ae(a, s) for a, s in grp],
                {"cid": cid, "copies": int(state.extra.get(cid, 0)),
                 "uses": len(grp)},
                reorder=False, alt=None, genuine=True))
    used_by = {}
    for a, s in specs:
        uids = list(a.get("uids") or ())
        if a.get("inst_uid") is not None and any(
                c.get("kind") in ("consume_own", "consume_self")
                for c in s["costs"]):
            uids.append(a.get("inst_uid"))
        for u in set(uids):
            used_by.setdefault(u, set()).add((a.get("type"), a.get("cid")))
    for u, users in used_by.items():
        if len(users) >= 2:
            cid = None
            for z in ("hand", "mzone", "emz"):
                for x in getattr(state, z):
                    if x["uid"] == u:
                        cid = x["cid"]
            out.append(conflict(
                "same_entity_repeated_as_material",
                [{"uid": u, "cid": cid, "name": ID.name(cid) if cid else None}],
                [{"type": t, "cid": c} for t, c in sorted(users)],
                {"uid": u}, reorder=False, alt=None, genuine=False))
    if len(ex) >= 2 and not state.emz:
        out.append(conflict(
            "zone_occupation", [], [ae(a, s) for a, s in ex],
            {"zone": "emz", "capacity": 1}, reorder=True, alt=None,
            genuine=False, evidence={"extra_summons": len(ex)}))
    f_spells = [(a, s) for a, s in specs if s["type"] == "activate_place"]
    if len(f_spells) >= 2 and not state.fzone:
        out.append(conflict(
            "zone_occupation", [], [ae(a, s) for a, s in f_spells],
            {"zone": "fzone", "capacity": 1}, reorder=True, alt=None,
            genuine=True))
    empty_req = [(a, s) for a, s in starters
                 if any(d.get("kind") == "field_empty"
                        for d in (a.get("eff") or {}).get("demands") or ())]
    put_field = [(a, s) for a, s in starters
                 if any(p.get("kind") == "hand_to_field"
                        for p in s["production"])]
    if empty_req and put_field:
        out.append(conflict(
            "empty_field_condition_conflict", [],
            [ae(empty_req[0][0], empty_req[0][1])]
            + [ae(a, s) for a, s in put_field[:3]],
            {"condition": "field_empty"}, reorder=True, alt=None,
            genuine=False, evidence={"empty_first": True}))
    return out
