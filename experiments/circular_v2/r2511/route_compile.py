"""Per-hand route solver and template compiler (R25.11)."""
import json
import time
from collections import Counter

from experiments.circular_v2.r25102 import decks as DK
from experiments.circular_v2.r25102 import hand_search as HS
from experiments.circular_v2.r2511 import constants as K
from experiments.circular_v2.r2511 import reqsim

_POOL = {}
_DECK = {}


def _fresh_pool():
    if "p" not in _POOL:
        import experiments.circular_v2.r25101.formal_patch as FP
        FP.patch_formal()
        pool = DK.fresh_pool()
        fillers = DK.neutral_fillers(pool, 80)
        deck = DK.build_component_deck(
            pool, counts={c: 3 for c in K.COMPONENTS},
            extra=list(K.EXTRA_FIXED), size=40, fillers=fillers)
        _POOL["p"] = pool
        _POOL["fillers"] = fillers
        _POOL["deck"] = deck
        _POOL["deck_fill"] = sorted(set(int(x) for x in deck["fillers"]))
    return _POOL["p"], _POOL["deck"], _POOL["fillers"], _POOL["deck_fill"]


def make_hand(hvec, fillers):
    hand = []
    for cid, n in zip(K.COMPONENTS, hvec):
        hand += [int(cid)] * int(n)
    hand += [int(c) for c in fillers[:K.HAND_SIZE - len(hand)]]
    return hand


def hand_key(hvec):
    return "".join(str(int(x)) for x in hvec)


def _self_hand_fn(pool):
    cache = {}

    def fn(cid, eid):
        key = (int(cid), str(eid))
        if key not in cache:
            ok = False
            for a in pool.actions(int(cid)):
                if a.get("eid") == eid and any(
                        m.get("self") and m.get("op") == "to_hand"
                        for m in a.get("moves") or ()):
                    ok = True
                    break
            cache[key] = ok
        return cache[key]

    return fn


def compile_template(st, hand, extra_used, self_hand_fn=None):
    req = reqsim.requirements(
        {"steps": st["steps"], "extra_used": extra_used}, hand,
        self_hand_fn=self_hand_fn)
    if not req["valid"]:
        return None, req
    comp_hand = Counter(int(c) for c in hand
                        if int(c) in set(K.COMPONENTS))
    left = Counter(comp_hand)
    for cid, n in zip(K.COMPONENTS, req["hand_req"]):
        left[int(cid)] -= int(n)
    n_fill = len(hand) - sum(comp_hand.values())
    left_fill = n_fill - int(req["filler_req"])
    if left_fill < 0:
        return None, req
    final_hand = Counter({int(k): int(v) for k, v in st["hand"].items()
                          if int(v) > 0})
    add = Counter(final_hand)
    for cid, n in left.items():
        add[int(cid)] -= int(n)
    # fillers are interchangeable generic hand slots; remove the leftover ones
    need = int(left_fill)
    for cid in sorted(k for k in add if int(k) not in K.COMPONENTS and
                      int(k) not in (2463794, 49867899, 28143384, 46640168)):
        take = min(need, int(add[cid]))
        add[cid] -= take
        need -= take
    if need > 0 or any(v < 0 for v in add.values()):
        return None, req
    for cid in [k for k, v in list(add.items()) if int(v) == 0]:
        del add[cid]
    zones = {z: {str(int(k)): int(v) for k, v in sorted(st[z].items())
                 if int(v) > 0} for z in ("field", "grave", "banished", "szone")}
    tpl = {
        "hand_req": list(req["hand_req"]),
        "filler_req": int(req["filler_req"]),
        "filler_left": int(left_fill),
        "deck_req": {str(int(k)): int(v) for k, v in sorted(
            st["deck_req"].items()) if int(v) > 0},
        "extra_req": {str(int(k)): int(v) for k, v in sorted(
            st["extra_req"].items()) if int(v) > 0},
        "normal_used": bool(st["normal_used"]),
        "locks": [dict(x) if isinstance(x, dict) else x
                  for x in (st.get("locks") or [])],
        "hopt": {str(k): int(v) for k, v in sorted(st["hopt"].items())
                 if int(v) > 0},
        "sp_used": {str(k): int(v) for k, v in
                    sorted((st.get("sp_used") or {}).items())
                    if int(v) > 0},
        "equips": [dict(e) for e in
                   ((st.get("flags") or {}).get("equips") or [])],
        "xyz_mats": {str(k): [int(x) for x in v] for k, v in
                     ((st.get("flags") or {}).get("xyz_mats") or {}).items()},
        "zones": zones,
        "hand_add": {str(int(k)): int(v) for k, v in sorted(add.items())
                     if int(v) > 0},
        "depth": len(st["steps"]),
    }
    return tpl, req


def sig_of(tpl):
    return json.dumps(tpl, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":"))


def compact_steps(steps):
    keep = ("op", "card", "effect", "search", "discard", "targets",
            "materials", "target", "material_zones", "source_zone",
            "trigger_event", "costs", "or_op")
    out = []
    for s in steps:
        d = {k: s[k] for k in keep if s.get(k) is not None}
        if d.get("trigger_event"):
            te = d["trigger_event"]
            d["trigger_event"] = {k: te.get(k) for k in
                                  ("kind", "cid", "from_zone", "to_zone")}
        out.append(d)
    return out


def solve_one(args):
    hvec, mode, cfg = args
    pool, deck, fillers, deck_fill = _fresh_pool()
    hand = make_hand(hvec, fillers)
    opts = {"inert_cids": deck_fill, "inert_mode": mode,
            "forbid_deck_cids": deck_fill, "forbid_extra_cids": deck_fill}
    t0 = time.time()
    res = HS.solve_hand(
        pool, deck, hand, opts=opts, max_depth=cfg["max_depth"],
        max_expansions=cfg["max_expansions"], time_limit=cfg["time_limit"],
        max_states=cfg["max_states"], route_cap=1,
        experiment="r2511:lib", compute_capabilities="none",
        return_states=True)
    states = res.get("_states") or []
    tpl_by_sig, invalid, invalid_examples = {}, 0, []
    shfn = _self_hand_fn(pool)
    for st in states:
        tpl, req = compile_template(st, hand, st["extra_req"], shfn)
        if tpl is None:
            invalid += 1
            if len(invalid_examples) < 2:
                invalid_examples.append({
                    "steps": compact_steps(st["steps"]),
                    "req": {k: req[k] for k in (
                        "hand_req", "filler_req", "other_hand_demand")}})
            continue
        sg = sig_of(tpl)
        prev = tpl_by_sig.get(sg)
        if prev is None or len(st["steps"]) < prev["depth"]:
            tpl = dict(tpl)
            if cfg.get("store_steps"):
                tpl["steps"] = compact_steps(st["steps"])
            tpl_by_sig[sg] = tpl
    templates = list(tpl_by_sig.values())
    for t in templates:
        t["source_hand"] = list(hvec)
        t["solver_status"] = res.get("status")
    return {
        "hvec": list(hvec), "hand": hand, "status": res.get("status"),
        "stats": {k: res.get("stats", {}).get(k) for k in
                  ("expanded", "visited", "stop_reason", "seconds")},
        "n_states": res.get("n_states"), "n_templates": len(templates),
        "invalid_states": invalid, "invalid_examples": invalid_examples,
        "templates": templates, "seconds": round(time.time() - t0, 2),
    }


