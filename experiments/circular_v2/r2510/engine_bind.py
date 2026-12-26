"""Engine binding and filler helpers split from engine_verify."""
import sqlite3
from collections import Counter

from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r259 import engine_choose as EC

from . import paths as P


EC_CODE_IN = None


def _patch_choose():
    if not hasattr(EC, "_code_in"):
        EC._code_in = lambda label, cid: ("c%d" % int(cid)) in (label or "")
    else:
        EC._code_in = lambda label, cid: ("c%d" % int(cid)) in (label or "")


def _neutral_fillers(pool, exclude_filters=(), exclude_cids=()):
    con = sqlite3.connect(f"file:{P.CARD_DB}?mode=ro", uri=True)
    try:
        rows = con.execute(
            "select d.id from datas d join texts t on t.id=d.id "
            "where (d.type & 0x21)=0x1 and (d.type & 0x4000)=0 "
            "and (d.type & 0x40)=0 and (d.type & 0x2000)=0 "
            "and (d.type & 0x800000)=0 and (d.type & 0x4000000)=0 "
            "and (d.type & 0x1000000)=0 and d.level between 1 and 4 "
            "order by d.id limit 900").fetchall()
    finally:
        con.close()
    excl = set(int(x) for x in exclude_cids)
    out = []
    for (cid,) in rows:
        cid = int(cid)
        if cid in excl:
            continue
        if any(pool.matches(cid, f) for f in exclude_filters if f):
            continue
        out.append(cid)
    return out


def _route_source_cards(route):
    cids = {int(route["target"])}
    for s in route["steps"]:
        for k in ("card", "target"):
            if s.get(k) is not None:
                cids.add(int(s[k]))
        for k in ("search", "discard", "targets", "materials"):
            for c in s.get(k) or ():
                if c is not None:
                    cids.add(int(c))
    return cids


def _route_filters(pool, route):
    out = []
    for cid in _route_source_cards(route):
        if cid not in pool.main_set and cid not in pool.extra_set:
            continue
        for a in pool.actions(cid):
            for m in a.get("moves") or ():
                f = m.get("filter") or {}
                if f:
                    out.append(f)
    return out


def bind_slots(pool, route, filler_variant=0, slot_overrides=None):
    reqs = route["opening_requirements"]
    overrides = {int(k): int(v) for k, v in (slot_overrides or {}).items()}
    if len(reqs) > 5:
        return {"ok": False, "error": "opening_slots_gt_5"}
    comp_cids = set(int(x) for x in route.get("deck_req") or {}) | \
        set(int(x) for x in route.get("extra_req") or {})
    used = set(comp_cids) | {int(route["target"])} | set(overrides.values())
    filters = _route_filters(pool, route)
    fillers = _neutral_fillers(pool, exclude_filters=(), exclude_cids=used)
    safe = [c for c in fillers
            if not any(pool.matches(c, f) for f in filters)]
    neutral = safe if len(safe) >= 70 else fillers
    if filler_variant:
        neutral = neutral[filler_variant:] + neutral[:filler_variant]
    slot_map, bindings, fi = {}, [], 0
    for r in reqs:
        slot = int(r["slot"])
        if slot in overrides:
            chosen = overrides[slot]
            slot_map[slot] = chosen
            used.add(chosen)
            bindings.append({"slot": slot, "cid": chosen,
                             "name": C.name(chosen), "mode": "override",
                             "filter": r.get("filter") or {}})
            continue
        if r.get("card") is not None:
            slot_map[slot] = int(r["card"])
            bindings.append({"slot": slot, "cid": int(r["card"]),
                             "name": C.name(int(r["card"])), "mode": "given"})
            continue
        flt = r.get("filter") or {}
        chosen, mode = None, None
        if flt:
            cands = [c for c in pool.query(flt, zone="DECK")
                     if c not in used]
            cands.sort(key=lambda c: (0 if c in neutral else 1,
                                      len(pool.feat(c)["actions"]), c))
            if cands:
                chosen, mode = cands[0], "filtered"
        if chosen is None:
            while fi < len(neutral) and neutral[fi] in used:
                fi += 1
            if fi >= len(neutral):
                return {"ok": False, "error": "not_enough_neutral_fillers"}
            chosen, mode = neutral[fi], "neutral"
            fi += 1
        used.add(chosen)
        slot_map[slot] = int(chosen)
        bindings.append({"slot": slot, "cid": int(chosen),
                         "name": C.name(int(chosen)), "mode": mode,
                         "filter": flt, "filter_desc": r.get("filter_desc")})
    hand_count = Counter()
    for r in reqs:
        hand_count[slot_map[int(r["slot"])]] += 1
    deck_count = Counter()
    for k, v in (route.get("deck_req") or {}).items():
        deck_count[int(k)] += int(v)
    total = hand_count + deck_count
    over = {str(k): int(v) for k, v in total.items() if v > 3}
    if over:
        return {"ok": False, "error": "copy_limit_exceeded", "over": over}
    main = [int(route["target"])]
    main = []
    for r in reqs:
        main.append(slot_map[int(r["slot"])])
    for k, v in deck_count.items():
        main += [k] * v
    extra = []
    for k, v in (route.get("extra_req") or {}).items():
        extra += [int(k)] * min(3, int(v))
    hand_slots = [slot_map[int(r["slot"])] for r in reqs]
    hand_fill = []
    for c in neutral:
        if len(main) + len(hand_fill) >= 39 and len(hand_fill) >= 5 - len(hand_slots):
            pass
    main_comp = list(main)
    while len(main) < 40:
        take = next((c for c in neutral if (main + hand_slots).count(c) < 3
                     and c not in main), None)
        if take is None:
            take = next((c for c in neutral
                         if (main + hand_slots).count(c) < 3), None)
        if take is None:
            return {"ok": False, "error": "not_enough_fillers"}
        main.append(take)
    hand = list(hand_slots)
    while len(hand) < 5:
        take = next((c for c in neutral
                     if (main + hand).count(c) < 3 and c not in hand), None)
        if take is None:
            take = next((c for c in neutral if (main + hand).count(c) < 3), None)
        if take is None:
            return {"ok": False, "error": "not_enough_hand_fillers"}
        hand.append(take)
    return {"ok": True, "slot_map": slot_map, "bindings": bindings,
            "main": main, "extra": extra, "hand": hand,
            "components_main": main_comp,
            "fillers_main": [c for c in main if c not in set(main_comp)],
            "fillers_hand": [c for c in hand if c not in set(hand_slots)]}


