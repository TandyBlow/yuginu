"""Compile per-route hand/deck/extra resource requirements from step records."""
from collections import Counter

from experiments.circular_v2.r2511 import constants as K


def compile_steps(steps, hand0, self_hand_fn=None):
    """Return {hand_req, filler_req, deck_req, extra_req, errors}.

    hand_req is a length-7 component count tuple.  The simulation follows the
    recorded step order: consume the hand source card, add searched cards,
    then pay discards / hand costs / hand materials.
    """
    comp = {int(c): i for i, c in enumerate(K.COMPONENTS)}
    filler_set = set(int(c) for c in hand0
                     if int(c) not in comp and int(c) not in
                     (2463794, 49867899, 28143384, 46640168))
    avail = Counter()
    demand = Counter()
    touched = Counter()
    errors = []

    def consume(cid):
        cid = int(cid)
        touched[cid] += 1
        if avail[cid] > 0:
            avail[cid] -= 1
        else:
            demand[cid] += 1

    prev_alive = False
    for st in steps or ():
        op = st.get("op")
        card = st.get("card")
        src = str(st.get("source_zone") or "").upper()
        if op in ("activate", "trigger") and src == "HAND" and card is not None:
            consume(card)
        if op == "normal_summon" and card is not None:
            consume(card)
        for c in st.get("search") or ():
            if c is not None:
                avail[int(c)] += 1
        if st.get("or_op") == "to_hand":
            for c in st.get("targets") or ():
                if c is not None:
                    avail[int(c)] += 1
        if self_hand_fn is not None and op in ("activate", "trigger") and                 card is not None and self_hand_fn(int(card), st.get("effect")):
            avail[int(card)] += 1
        seen_disc = set()
        for c in st.get("discard") or ():
            if c is None:
                continue
            consume(c)
            seen_disc.add(int(c))
        for c in st.get("costs") or ():
            cid = c.get("cid")
            if cid is None or c.get("self"):
                continue
            cid = int(cid)
            z = str(c.get("zone") or "").upper()
            if z == "HAND" and cid not in seen_disc:
                if cid == int(card) and src == "HAND":
                    continue
                consume(cid)
                seen_disc.add(cid)
        mats = [int(x) for x in (st.get("materials") or ()) if x is not None]
        mzs = [str(x).lower() for x in (st.get("material_zones") or ())]
        for i, c in enumerate(mats):
            if i < len(mzs) and mzs[i] == "hand":
                consume(c)
        te = st.get("trigger_event") or {}
        if str(te.get("from_zone") or "").upper() == "HAND" and \
                te.get("cid") is not None:
            c = int(te["cid"])
            if touched[c] == 0 and not (op == "trigger" and src == "HAND"):
                consume(c)
        prev_alive = bool(demand) or prev_alive
        _ = prev_alive

    hand_req = [0] * K.N
    filler_req = 0
    other = []
    for cid, n in demand.items():
        if cid in comp:
            hand_req[comp[cid]] += int(n)
        elif cid in filler_set:
            filler_req += int(n)
        else:
            other.append((cid, int(n)))
    return {"hand_req": tuple(hand_req), "filler_req": filler_req,
            "other_hand_demand": other, "errors": errors,
            "demand": dict(demand)}


def check_against_hand(out, hand0):
    comp = {int(c): i for i, c in enumerate(K.COMPONENTS)}
    hc = Counter(int(c) for c in hand0)
    ok = True
    for cid, i in comp.items():
        if out["hand_req"][i] > hc.get(cid, 0):
            ok = False
    n_comp = sum(int(hc.get(cid, 0)) for cid in comp)
    if int(out.get("filler_req") or 0) > len(hand0) - n_comp:
        ok = False
    if out["other_hand_demand"]:
        ok = False
    return ok


def requirements(route, hand0, self_hand_fn=None):
    steps = route.get("steps") or []
    out = compile_steps(steps, hand0, self_hand_fn=self_hand_fn)
    extra = Counter({int(k): int(v) for k, v in
                     (route.get("extra_used") or {}).items()})
    deck = Counter({int(k): int(v) for k, v in
                    (route.get("deck_used") or {}).items()})
    return {"hand_req": out["hand_req"], "filler_req": out["filler_req"],
            "other_hand_demand": out["other_hand_demand"],
            "deck_req": dict(deck), "extra_req": dict(extra),
            "valid": check_against_hand(out, hand0)}
