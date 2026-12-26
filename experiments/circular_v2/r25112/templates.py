"""Route-template compilation, capability attachment and evidence routes."""
from collections import Counter

from experiments.circular_v2.r25101 import formal_record as FR
from experiments.circular_v2.r25102 import hand_state as HS
from experiments.circular_v2.r25102 import record as REC
from experiments.circular_v2.r25112 import capabilities as CAPS
from experiments.circular_v2.r25112 import constants as K
from experiments.circular_v2.r25112 import paths as P

EXTRA_SET = set(K.EXTRA_BASE)
COMP_INDEX = {int(c): i for i, c in enumerate(K.COMPONENTS)}


def compile_steps(steps, hand0, self_hand_fn=None):
    """Entity-flow demand ledger: minimal component/filler copies from hand."""
    avail, demand = Counter(), Counter()
    filler_set = set(int(c) for c in hand0 if int(c) not in COMP_INDEX and
                     int(c) not in EXTRA_SET)

    def consume(cid):
        cid = int(cid)
        if avail[cid] > 0:
            avail[cid] -= 1
        else:
            demand[cid] += 1
    prev_disposed = set()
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
        if self_hand_fn is not None and op in ("activate", "trigger") and \
                card is not None and self_hand_fn(int(card), st.get("effect")):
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
                if cid == int(card or 0) and src == "HAND":
                    continue
                consume(cid)
                seen_disc.add(cid)
        mats = [int(x) for x in (st.get("materials") or ()) if x is not None]
        mzs = [str(x).lower() for x in (st.get("material_zones") or ())]
        for i, c in enumerate(mats):
            if i < len(mzs) and mzs[i] == "hand":
                consume(c)
        tgs = [int(x) for x in (st.get("targets") or ()) if x is not None]
        tzs = [str(x).upper() for x in (st.get("target_zones") or ())]
        for i, c in enumerate(tgs):
            if i < len(tzs) and tzs[i] == "HAND":
                consume(c)
        te = st.get("trigger_event") or {}
        if str(te.get("from_zone") or "").upper() == "HAND" and \
                te.get("cid") is not None:
            c = int(te["cid"])
            if c not in prev_disposed and demand[c] == 0 and \
                    not (op == "trigger" and src == "HAND"):
                consume(c)
        disposed = set()
        for c in st.get("discard") or ():
            if c is not None:
                disposed.add(int(c))
        for c in st.get("costs") or ():
            if c.get("cid") is not None and not c.get("self"):
                disposed.add(int(c["cid"]))
        for c in st.get("materials") or ():
            if c is not None:
                disposed.add(int(c))
        prev_disposed = disposed
    hand_req = [0] * K.N
    filler_req = 0
    other = []
    for cid, n in demand.items():
        if cid in COMP_INDEX:
            hand_req[COMP_INDEX[cid]] += int(n)
        elif cid in filler_set:
            filler_req += int(n)
        else:
            other.append((cid, int(n)))
    return {"hand_req": tuple(hand_req), "filler_req": filler_req,
            "other_hand_demand": other}
def check_req(out, hand0):
    hc = Counter(int(c) for c in hand0)
    for cid, i in COMP_INDEX.items():
        if out["hand_req"][i] > hc.get(cid, 0):
            return False
    n_comp = sum(int(hc.get(cid, 0)) for cid in COMP_INDEX)
    if int(out["filler_req"]) > len(hand0) - n_comp:
        return False
    return not out["other_hand_demand"]
def _zones(st):
    return {z: {str(int(k)): int(v) for k, v in sorted(st[z].items())
                if int(v) > 0}
            for z in ("field", "grave", "banished", "szone")}
def compact_steps(steps):
    keep = ("op", "card", "effect", "search", "discard", "targets",
            "materials", "target", "material_zones", "target_zones",
            "source_zone", "trigger_event", "costs", "or_op")
    out = []
    for s in steps or ():
        d = {k: s[k] for k in keep if s.get(k) is not None}
        if d.get("trigger_event"):
            te = d["trigger_event"]
            d["trigger_event"] = {k: te.get(k) for k in
                                  ("kind", "cid", "from_zone", "to_zone")}
        out.append(d)
    return out
def _norm_obj(x):
    if isinstance(x, dict):
        return tuple(sorted((str(k), _norm_obj(v)) for k, v in x.items()))
    if isinstance(x, (list, tuple)):
        return tuple(_norm_obj(v) for v in x)
    return x
def compile_template(st, hand0, pool, opts, mode, shfn):
    steps = st.get("steps") or []
    if not steps:
        return None, "empty_steps"
    out = compile_steps(steps, hand0, self_hand_fn=shfn)
    if not check_req(out, hand0):
        return None, "bad_hand_req"
    caps = CAPS.evaluate(pool, st, opts)
    tpl = {
        "mode": mode, "hand_req": list(out["hand_req"]),
        "filler_req": int(out["filler_req"]),
        "deck_req": {str(int(k)): int(v) for k, v in
                     sorted(st["deck_req"].items()) if int(v) > 0},
        "extra_req": {str(int(k)): int(v) for k, v in
                      sorted(st["extra_req"].items()) if int(v) > 0},
        "normal_used": bool(st["normal_used"]),
        "locks": [dict(x) if isinstance(x, dict) else x
                  for x in (st.get("locks") or [])],
        "hopt": {str(k): int(v) for k, v in sorted(st["hopt"].items())
                 if int(v) > 0},
        "sp_used": {str(k): int(v) for k, v in
                    sorted((st.get("sp_used") or {}).items()) if int(v) > 0},
        "equips": [dict(e) for e in
                   ((st.get("flags") or {}).get("equips") or [])],
        "xyz_mats": {str(k): [int(x) for x in v] for k, v in
                     ((st.get("flags") or {}).get("xyz_mats") or {}).items()},
        "zones": _zones(st),
        "hand_left": {str(int(c)): int(st["hand"].get(c, 0))
                      for c in K.COMPONENTS if int(st["hand"].get(c, 0)) > 0},
        "depth": len(steps), "caps": caps,
    }
    tpl["tid"] = P.short_hash(tpl)
    return tpl, None


def template_sig(tpl):
    return P.short_hash(*(tpl.get(k) for k in (
        "hand_req", "filler_req", "deck_req", "extra_req", "normal_used",
        "locks", "hopt", "sp_used", "equips", "xyz_mats", "zones",
        "hand_left", "caps")))


def extra_available(req, variant):
    caps = K.extra_caps(variant)
    for k, v in (req or {}).items():
        if int(v) > int(caps.get(int(k), 0)):
            return False
    return True


def route_of(pool, st, hand0, deck, caps=None):
    steps = [REC.step_view(pool, s) for s in st.get("steps") or ()]
    caps = caps if caps is not None else CAPS.evaluate(pool, st)
    return {
        "route_id": REC.route_id(hand0, deck, steps, None),
        "hand": [int(c) for c in hand0],
        "steps": steps,
        "final_zones": HS.zone_summary(st),
        "deck_used": {str(int(k)): int(v) for k, v in
                      sorted(st["deck_req"].items()) if int(v) > 0},
        "extra_used": {str(int(k)): int(v) for k, v in
                       sorted(st["extra_req"].items()) if int(v) > 0},
        "normal_used": bool(st["normal_used"]),
        "equips": [dict(e) for e in
                   ((st.get("flags") or {}).get("equips") or [])],
        "xyz_mats": {str(k): [int(x) for x in v] for k, v in
                     ((st.get("flags") or {}).get("xyz_mats") or {}).items()},
        "caps": caps,
    }
