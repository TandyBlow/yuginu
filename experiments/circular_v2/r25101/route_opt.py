"""Generic route auto-improvement: replace searched entity, reuse suffix."""
import time

from experiments.circular_v2.r25101 import dependency as DEP
from experiments.circular_v2.r25101 import formal_key as FK
from experiments.circular_v2.r25101 import formal_patch as FP
from experiments.circular_v2.r25101 import formal_record as FR
from experiments.circular_v2.r25101 import route_match as RM
from experiments.circular_v2.r25101 import route_model as RO
from experiments.circular_v2.r25101 import verify as VF

EXPERIMENTS = ("A", "B", "C", "D", "E", "F", "G", "H", "I", "J", "K")


def candidate_cids(pool, flt):
    try:
        rows = pool.query(flt or {}, zone="DECK")
    except Exception:
        rows = []
    return sorted({int(c) for c in rows})






def optimize_route(pool, route, experiments=EXPERIMENTS, do_verify=True,
                   max_verify=80, max_states=32, opts=None,
                   include_original_candidate=False):
    t0 = time.time()
    plan = DEP.replacement_plan(pool, route)
    orig = dict(route)
    orig_rv = RO.route_resources(orig)
    out = {
        "route_id": orig.get("route_id"), "target": route.get("target"),
        "plan": plan, "orig_resources": orig_rv,
        "orig_predicates": sorted(RO.route_predicates(orig)),
        "status": FK.UNKNOWN, "candidates": [], "verified": [],
        "experiments": {}, "failures": [], "seconds": 0.0,
    }
    if not plan.get("ok"):
        out["status"] = FK.UNSUPPORTED
        return out
    old = int(plan["entity"])
    cands = candidate_cids(pool, plan["search_filter"])
    if not include_original_candidate:
        cands = [c for c in cands if c != old]
    out["candidate_count"] = len(cands)
    out["candidates"] = cands
    seen_route_ids = set()
    successes = []
    for cand in cands:
        mapping = {old: cand}
        row = {"candidate": cand, "modes": []}
        for drop_extra in (True, False):
            if not drop_extra and not any(
                    (r.get("card") is None or r.get("slot") != 0)
                    for r in route.get("opening_requirements") or ()
                    if r.get("slot") != 0):
                continue
            rep = RM.replay(pool, route, mapping=mapping,
                            drop_extra=drop_extra, opts=opts,
                            max_states=max_states)
            mode_row = {"drop_extra": drop_extra, "ok": rep["ok"],
                        "failed_at": rep.get("failed_at"),
                        "n_states": rep.get("n_states", 0),
                        "truncated": rep.get("truncated")}
            row["modes"].append(mode_row)
            if not rep["ok"]:
                out["failures"].append({
                    "candidate": cand, "drop_extra": drop_extra,
                    "failed_at": rep.get("failed_at"),
                    "spec": rep.get("spec")})
                continue
            for st in rep["states"]:
                if st.get("steps") and st["steps"][0].get("search"):
                    got = [c for c in st["steps"][0]["search"] if c is not None]
                    if got and int(got[0]) != int(cand):
                        continue
                for exp in ("base",) + tuple(experiments):
                    rec = FR.record_route(pool, st, route["target"],
                                          experiment=exp, opts=opts)
                    if rec["route_id"] in seen_route_ids:
                        continue
                    seen_route_ids.add(rec["route_id"])
                    rec["_candidate"] = cand
                    rec["_drop_extra"] = drop_extra
                    rec["_st"] = st
                    successes.append(rec)
                    row["modes"][-1].setdefault("routes", []).append(
                        rec["route_id"])
        out["candidate_outcomes"] = out.get("candidate_outcomes", []) + [row]
    successes.sort(key=lambda r: (RO.route_resources(r).get("opening_slots"),
                                  RO.route_resources(r).get("normal_used"),
                                  r["route_id"]))
    if do_verify:
        for rec in successes[:max_verify]:
            st = rec.pop("_st")
            v = VF.verify_route(pool, rec)
            v["_st"] = st
            out["verified"].append(v)
    else:
        for rec in successes:
            rec.pop("_st", None)
        out["verified"] = successes
    # per-experiment report rows
    for exp in experiments:
        rows = []
        for rec in out["verified"]:
            ok_goal = _exp_ok(exp, rec, orig, orig_rv)
            if not ok_goal:
                continue
            if rec.get("status") != FK.VERIFIED:
                continue
            rows.append(_summary(rec, orig, orig_rv))
        # also include engine-rejected goal matches separately
        rejected = []
        for rec in out["verified"]:
            if _exp_ok(exp, rec, orig, orig_rv) and \
                    rec.get("status") != FK.VERIFIED:
                rejected.append({
                    "route_id": rec.get("route_id"),
                    "candidate": rec.get("_candidate"),
                    "status": rec.get("status"),
                    "failure": VF._failure(rec.get("engine_verify") or {})})
        out["experiments"][exp] = {
            "goal": _goal_desc(exp),
            "verified_count": len(rows),
            "engine_rejected_count": len(rejected),
            "routes": rows,
            "engine_rejected": rejected,
        }
    # strip heavy state objects before returning to caller
    for rec in out["verified"]:
        rec.pop("_st", None)
    n_ok = sum(1 for r in out["verified"]
               if r.get("status") == FK.VERIFIED)
    out["n_route_successes"] = len(seen_route_ids)
    out["n_verified"] = n_ok
    if any(_exp_ok(e, r, orig, orig_rv) for e in experiments
           for r in out["verified"] if r.get("status") == FK.VERIFIED):
        out["status"] = FK.VERIFIED
    elif out["verified"]:
        out["status"] = FK.ENGINE_REJECTED
    elif successes:
        out["status"] = FK.BUDGET_EXHAUSTED
    else:
        out["status"] = FK.PROVEN_IMPOSSIBLE if cands else FK.UNSUPPORTED
    out["seconds"] = round(time.time() - t0, 2)
    return out



from experiments.circular_v2.r25101.route_opt_summary import (_exp_ok,
    _goal_desc, _summary)
