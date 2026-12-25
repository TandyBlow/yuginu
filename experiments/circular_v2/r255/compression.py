"""Tactic compression: fewer cards under two separate objectives."""
from collections import Counter

from . import compile_plan as CP, incremental as INC, planner as PL
from . import probability as PRB, synthesize as SY

PAYOFF_OPS = ("search", "send_to_grave", "summon_deck", "revive",
              "summon_from_hand", "summon_self", "destroy", "draw",
              "set_szone")


def _output_key(plan):
    outs = []
    for o in plan.get("outcomes") or ():
        for mv in o.get("moves") or ():
            if mv.get("op") in PAYOFF_OPS:
                outs.append((mv.get("op"), mv.get("target")))
    return tuple(sorted(set(outs)))


def _slot_total(req_main, req_extra):
    return sum(int(v) for v in (req_main or {}).values()) + \
        sum(int(v) for v in (req_extra or {}).values())


def _deck_from_plan(host, req_main, req_extra):
    if host:
        inc = INC.incremental(host, req_main, req_extra)
        rm = INC.add_remove_plan(host, req_main, req_extra)
        rem = {str(x["cid"]): int(x["count"])
               for x in rm.get("suggested_remove") or ()}
        out = INC.mutate_host(host, add_main=inc["added_main"],
                              remove_main=rem,
                              add_extra=inc["added_extra"])
        if out.get("ok"):
            return out["deck"]
        return INC.mutate_host(host, add_main=inc["added_main"],
                               add_extra=inc["added_extra"])["deck"]
    from . import deckbuild as DB
    d, _ = DB.build_deck(req_main, req_extra)
    return d


def coverage_of(host, plan, req_main, req_extra):
    deck = _deck_from_plan(host, req_main, req_extra)
    main_c = Counter(int(x) for x in deck.get("main") or ())
    extra_c = Counter(int(x) for x in deck.get("extra") or ())
    hand_req = plan.get("hand_init") or ()
    return PRB.prob_tactic(main_c, req_main, hand_req, req_extra, extra_c)


def _candidate_plans(plan, removed, host, opts):
    start = [int(x) for x in (plan.get("start") or ())]
    if not start:
        return []
    keep = [int(c) for c in (plan.get("cards") or ()) if int(c) != int(removed)]
    uni = []
    for c in keep:
        if c not in uni:
            uni.append(c)
    if host:
        for c in host.get("main") or ():
            c = int(c)
            if c not in uni:
                uni.append(c)
    o = {"max_depth": opts.get("max_depth", 4),
         "max_states": opts.get("max_states", 160),
         "max_plans": opts.get("max_plans", 6),
         "target_cap": opts.get("target_cap", 3)}
    return PL.plan_from_start(start, uni, o).get("plans") or []


def compress(verify_res, host=None, opts=None):
    o = dict(opts or {})
    plan = verify_res.get("plan") or {}
    if not verify_res.get("ok") and verify_res.get("level") not in ("T4", "T5"):
        return {"status": "needs_verified_tactic",
                "level": verify_res.get("level")}
    tac = verify_res.get("tactic") or {}
    meta = tac.get("meta") or {}
    req_main = meta.get("required_main") or {}
    req_extra = meta.get("required_extra") or {}
    base_slots = _slot_total(req_main, req_extra)
    out_key = _output_key(plan)
    cov0 = coverage_of(host, plan, req_main, req_extra)
    start = [int(x) for x in (plan.get("start") or ())]
    tried = []
    best_a, best_b = None, None
    for cid in [int(c) for c in (plan.get("cards") or ())]:
        if cid in start:
            continue
        cands = _candidate_plans(plan, cid, host, o)
        for cp in cands:
            if not cp.get("steps"):
                continue
            if not set(out_key) <= set(_output_key(cp)):
                tried.append({"removed": cid, "candidate_slots": None,
                              "reason": "output_changed"})
                continue
            v = SY.verify_plan(cp)
            meta2 = (v.get("tactic") or {}).get("meta") or {}
            rm2 = meta2.get("required_main") or {}
            re2 = meta2.get("required_extra") or {}
            slots2 = _slot_total(rm2, re2)
            cov2 = coverage_of(host, cp, rm2, re2)["probability"]
            rec = {"removed": cid, "candidate_slots": slots2,
                   "candidate_level": v.get("level"),
                   "candidate_status": v.get("status"),
                   "coverage": cov2, "plan": cp,
                   "tactic": v.get("tactic")}
            tried.append(rec)
            if v.get("ok") and slots2 < base_slots:
                if best_a is None or slots2 < best_a["candidate_slots"]:
                    best_a = rec
                if cov2 >= cov0["probability"] - 1e-12 and \
                        (best_b is None or
                         slots2 < best_b["candidate_slots"]):
                    best_b = rec
    return {
        "status": "tested",
        "original": {"slots": base_slots, "coverage": cov0["probability"],
                     "cards": plan.get("cards"), "outputs": list(out_key)},
        "objective_A": {
            "slots": best_a["candidate_slots"] if best_a else base_slots,
            "slots_saved": base_slots - best_a["candidate_slots"]
            if best_a else 0,
            "coverage": best_a["coverage"] if best_a else cov0["probability"],
            "removed": best_a["removed"] if best_a else None,
            "plan": best_a["plan"] if best_a else None,
            "tactic": best_a.get("tactic") if best_a else None},
        "objective_B": {
            "slots": best_b["candidate_slots"] if best_b else base_slots,
            "slots_saved": base_slots - best_b["candidate_slots"]
            if best_b else 0,
            "coverage": best_b["coverage"] if best_b else cov0["probability"],
            "removed": best_b["removed"] if best_b else None,
            "plan": best_b["plan"] if best_b else None,
            "tactic": best_b.get("tactic") if best_b else None},
        "tried": tried,
    }
