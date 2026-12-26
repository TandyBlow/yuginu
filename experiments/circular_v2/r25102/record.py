"""Hand-route recording, narration, summaries and card-usage extraction."""
import hashlib

from experiments.circular_v2.r25101 import formal_record as FR

from experiments.circular_v2.r25102 import capabilities as CAP
from experiments.circular_v2.r25102 import decks as DK
from experiments.circular_v2.r25102 import hand_state as HS
from experiments.circular_v2.r25102 import paths as P


def step_view(pool, s):
    return FR.step_view(pool, s)


def narrate(pool, steps):
    return FR.narrate(pool, {"steps": steps})


def usage_of_steps(steps, hand0):
    """Per-card usage tags across a route's steps."""
    init = {}
    for c in hand0:
        init.setdefault(int(c), 0)
        init[int(c)] += 1
    out = {c: {"initial_count": n, "uses": set(), "cost_kinds": set()}
           for c, n in init.items()}
    for s in steps or ():
        op = s.get("op")
        card = s.get("card")
        if op == "normal_summon" and card is not None:
            out.setdefault(int(card), {"initial_count": 0, "uses": set(),
                                       "cost_kinds": set()})["uses"].add(
                "normal_summon")
        if op in ("activate", "trigger") and card is not None:
            out.setdefault(int(card), {"initial_count": 0, "uses": set(),
                                       "cost_kinds": set()})["uses"].add(
                "own_effect:%s" % s.get("effect"))
        for c in s.get("search") or ():
            if c is not None:
                out.setdefault(int(c), {"initial_count": 0, "uses": set(),
                                        "cost_kinds": set()})["uses"].add(
                    "searched")
        for c in s.get("discard") or ():
            if c is not None:
                out.setdefault(int(c), {"initial_count": 0, "uses": set(),
                                        "cost_kinds": set()})["uses"].add(
                    "discard")
        for c in s.get("materials") or ():
            if c is not None:
                out.setdefault(int(c), {"initial_count": 0, "uses": set(),
                                        "cost_kinds": set()})["uses"].add(
                    "material")
        for c in s.get("targets") or ():
            if c is not None:
                out.setdefault(int(c), {"initial_count": 0, "uses": set(),
                                        "cost_kinds": set()})["uses"].add(
                    "target")
        for c in s.get("costs") or ():
            if c.get("cid") is not None:
                row = out.setdefault(int(c["cid"]), {
                    "initial_count": 0, "uses": set(), "cost_kinds": set()})
                row["uses"].add("cost")
                row["cost_kinds"].add(str(c.get("kind") or c.get("zone")))
    return {str(c): {"initial_count": r["initial_count"],
                     "uses": sorted(r["uses"]),
                     "cost_kinds": sorted(r["cost_kinds"])}
            for c, r in out.items()}


def route_id(hand0, deck, steps, target=None):
    raw = repr((sorted(int(c) for c in hand0), DK.deck_id(deck),
                int(target) if target is not None else None,
                [(s.get("op"), s.get("card"), s.get("effect"),
                  tuple(s.get("search") or ()), tuple(s.get("discard") or ()),
                  s.get("target"), tuple(s.get("materials") or ()),
                  tuple(s.get("targets") or ()),
                  tuple((c.get("cid"), c.get("zone"))
                        for c in s.get("costs") or ()))
                 for s in steps]))
    return "r25102-" + hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12]


def record_route(pool, st, hand0, deck, opts, target=None, experiment="",
                 with_terminal=True):
    steps = [step_view(pool, s) for s in st.get("steps") or ()]
    rid = route_id(hand0, deck, steps, target)
    rec = {
        "route_id": rid, "experiment": experiment,
        "target": int(target) if target is not None else None,
        "hand": [int(c) for c in hand0],
        "hand_names": [DK.name_of(c) for c in hand0],
        "deck_id": DK.deck_id(deck),
        "steps": steps,
        "narration": narrate(pool, st.get("steps") or ()),
        "final_zones": HS.zone_summary(st),
        "deck_used": {str(int(k)): int(v) for k, v in
                      sorted(st["deck_req"].items()) if int(v) > 0},
        "extra_used": {str(int(k)): int(v) for k, v in
                       sorted(st["extra_req"].items()) if int(v) > 0},
        "hopt_used": {str(k): int(v) for k, v in sorted(st["hopt"].items())
                      if int(v) > 0},
        "sp_used": {str(k): int(v) for k, v in
                    sorted((st.get("sp_used") or {}).items())
                    if int(v) > 0},
        "normal_used": bool(st["normal_used"]),
        "locks": st.get("locks") or [],
        "equips": [dict(e) for e in
                   ((st.get("flags") or {}).get("equips") or [])],
        "xyz_mats": {str(k): [int(x) for x in v] for k, v in
                     ((st.get("flags") or {}).get("xyz_mats") or {}).items()},
        "depth": len(steps),
        "resource_ledger": HS.ledger(st),
        "usage": usage_of_steps(steps, hand0),
        "status": "ABSTRACT_SEARCHED",
    }
    if with_terminal:
        prof = CAP.terminal_profile(pool, st, opts)
        rec["terminal"] = prof
        rec["capability_set"] = sorted(CAP.state_capability_set(pool, st, opts))
    return rec


def compact_state(pool, st, opts, cap_keys=None):
    keys = cap_keys if cap_keys is not None else \
        CAP.state_capability_set(pool, st, opts)
    return {
        "zones": HS.zone_summary(st),
        "ledger": HS.ledger(st),
        "capability_set": sorted(keys),
        "n_moves": len(CAP.legal_moves(st, pool, opts)),
        "depth": len(st.get("steps") or ()),
        "state_key": P.short_hash(HS.state_key(st)),
    }


def aggregate_states(pool, states, opts, hand0, max_units=True):
    cap_union, best_units, used = set(), {}, {}
    for st in states:
        keys = CAP.state_capability_set(pool, st, opts)
        cap_union |= keys
        for cid, act, src in CAP.potential_effects(pool, st, opts):
            for tag in CAP.classify_action(pool, cid, act):
                if tag.startswith(("removal:", "grave:", "negate:", "hand:",
                                   "lock:", "protect:", "value:")):
                    pass
    usage = {}
    ever_used = set()
    for st in states:
        for s in st.get("steps") or ():
            for k in ("card", "target"):
                if s.get(k) is not None:
                    ever_used.add(int(s[k]))
            for k in ("search", "discard", "materials", "targets"):
                for c in s.get(k) or ():
                    if c is not None:
                        ever_used.add(int(c))
            for c in s.get("costs") or ():
                if c.get("cid") is not None:
                    ever_used.add(int(c["cid"]))
    for c in hand0:
        usage.setdefault(str(int(c)), {"in_hand_initial": True,
                                       "ever_used": int(c) in ever_used})
    return {"capability_union": sorted(cap_union), "hand_usage": usage,
            "ever_used_cids": sorted(ever_used)}


def summarize_solution(res, pool, states_map=None):
    """Compact result without heavy state objects."""
    out = {k: v for k, v in res.items() if k not in ("states", "goal_states")}
    return out
