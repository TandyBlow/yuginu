"""Shared helpers for R25.10.2 batch experiments and multiprocessing."""
import concurrent.futures as CF
import time

from experiments.circular_v2.r25101 import formal_patch as FP

from experiments.circular_v2.r25102 import decks as DK
from experiments.circular_v2.r25102 import hand_search as HS
from experiments.circular_v2.r25102 import hand_state as HST

_POOL = {}


def worker_pool():
    FP.patch_formal()
    if "p" not in _POOL:
        _POOL["p"] = DK.fresh_pool()
    return _POOL["p"]


def component_deck(extra_copies=1, extra_extra=(), counts=3, size=40):
    pool = DK.fresh_pool()
    fillers = DK.neutral_fillers(pool, 80)
    extra = list(DK.EXTRA_CORE) + list(DK.EXTRA_UNLOCK) * int(extra_copies)
    extra += [int(c) for c in extra_extra]
    deck = DK.build_component_deck(
        pool, counts={c: int(counts) for c in DK.COMPONENT_CIDS},
        extra=extra, size=size, fillers=fillers)
    return deck, fillers


def filler_by_filter(pool, flt, exclude=(), not_component=True, normal_only=False,
                     reject_normal=False):
    used = set(int(c) for c in exclude)
    if not_component:
        used |= set(DK.COMPONENT_CIDS) | set(DK.EXTRA_CORE) | \
            set(DK.EXTRA_UNLOCK)
    out = []
    for cid in pool.query(flt or {}, zone="DECK"):
        if int(cid) in used:
            continue
        normal = bool(pool.feat(int(cid)).get("normal_summonable"))
        if normal_only and not normal:
            continue
        if reject_normal and normal:
            continue
        out.append(int(cid))
    if not out:
        return None
    out.sort(key=lambda c: (len(pool.feat(c).get("actions") or ()), c))
    return out[0]


def compact_route(rec):
    term = rec.get("terminal") or {}
    return {
        "route_id": rec.get("route_id"), "depth": rec.get("depth"),
        "normal_used": rec.get("normal_used"),
        "final_zones": rec.get("final_zones"),
        "deck_used": rec.get("deck_used"),
        "extra_used": rec.get("extra_used"),
        "hopt_used": rec.get("hopt_used"),
        "locks": rec.get("locks"),
        "usage": rec.get("usage"),
        "steps": rec.get("steps"),
        "units": term.get("units"),
        "legal_units": term.get("legal_units"),
        "conditional_units": term.get("conditional_units"),
        "unit_details": term.get("unit_details"),
        "competition": term.get("competition"),
        "capability_set": rec.get("capability_set"),
        "resource_ledger": rec.get("resource_ledger"),
    }


def run_job(job):
    t0 = time.time()
    pool = worker_pool()
    deck = job["deck"]
    hand = [int(c) for c in job["hand"]]
    opts = dict(job.get("opts") or {})
    res = HS.solve_hand(
        pool, deck, hand, opts=opts,
        max_depth=int(job.get("max_depth", 12)),
        max_expansions=int(job.get("max_expansions", 1500)),
        time_limit=float(job.get("time_limit", 20.0)),
        max_states=int(job.get("max_states", 4000)),
        prefix=job.get("prefix"),
        prefix_at_start=bool(job.get("prefix_at_start", False)),
        route_cap=int(job.get("route_cap", 4)),
        experiment=str(job.get("experiment") or ""),
        compute_capabilities=job.get("compute_capabilities", "routes"),
        initial_state=job.get("initial_state"),
        target=job.get("target"))
    out = {
        "job_id": job.get("job_id"),
        "tag": job.get("tag"), "hand_name": job.get("hand_name"),
        "experiment": res.get("experiment"),
        "hand": hand, "deck_id": res.get("deck_id"),
        "status": res.get("status"), "stats": res.get("stats"),
        "n_states": res.get("n_states"),
        "n_all_states": res.get("n_all_states"),
        "prefix_satisfied_states": res.get("prefix_satisfied_states"),
        "goal_met": res.get("goal_met"), "n_goal_states": res.get("n_goal_states"),
        "aggregate": res.get("aggregate"),
        "capability_union": res.get("capability_union"),
        "quick_capability_union": res.get("quick_capability_union"),
        "best_units": res.get("best_units"),
        "routes": [compact_route(r) for r in res.get("routes") or []],
        "goal_routes": [compact_route(r) for r in res.get("goal_routes") or []],
        "opts_summary": res.get("opts_summary"),
        "seconds": round(time.time() - t0, 2),
    }
    return out


def parallel_map(jobs, workers=6, fn=run_job, progress=None):
    if int(workers) <= 1 or len(jobs) <= 1:
        out = []
        for i, j in enumerate(jobs):
            out.append(fn(j))
            if progress and (i + 1) % progress == 0:
                print("progress %d/%d" % (i + 1, len(jobs)), flush=True)
        return out
    out = []
    with CF.ProcessPoolExecutor(max_workers=int(workers)) as ex:
        futs = [ex.submit(fn, j) for j in jobs]
        for i, fu in enumerate(CF.as_completed(futs)):
            out.append(fu.result())
            if progress and (i + 1) % progress == 0:
                print("progress %d/%d" % (i + 1, len(jobs)), flush=True)
    order = {j.get("job_id"): i for i, j in enumerate(jobs)}
    out.sort(key=lambda r: order.get(r.get("job_id"), 10 ** 9))
    return out


def prefix_wei():
    return [{"op": "activate", "card": 98567237, "effect": "e1",
             "search": [96576187]},
            {"op": "normal_summon", "card": 96576187}]


def prefix_lurrie():
    return [{"op": "activate", "card": 98567237, "effect": "e1",
             "search": [97651498]},
            {"op": "trigger", "card": 97651498, "effect": "e1"},
            {"op": "link_summon", "target": 2463794}]


def hand_types(pool, fillers):
    """Ten representative hands for P3/P4."""
    lf = filler_by_filter(pool, {"race_groups": [{"bits": 8}],
                                 "attr_groups": [{"bits": 16}]},
                          exclude=fillers[:5], reject_normal=True)
    lf_n = filler_by_filter(pool, {"race_groups": [{"bits": 8}],
                                   "attr_groups": [{"bits": 16}]},
                            exclude=fillers[:5], normal_only=True)
    self_sp = None
    for cid in pool.query({"race_groups": [{"bits": 8}],
                           "attr_groups": [{"bits": 16}]}, zone="DECK"):
        if int(cid) in set(DK.COMPONENT_CIDS):
            continue
        if pool.feat(int(cid)).get("hand_self_special"):
            self_sp = int(cid)
            break
    if self_sp is None:
        self_sp = 97651498
    gy = None
    for cid in pool.query({"race_groups": [{"bits": 8}],
                           "attr_groups": [{"bits": 16}]}, zone="DECK"):
        if int(cid) in set(DK.COMPONENT_CIDS):
            continue
        if pool.feat(int(cid)).get("gy_actions"):
            gy = int(cid)
            break
    if gy is None:
        gy = 60764609
    f0, f1, f2, f3 = fillers[0], fillers[1], fillers[2], fillers[3]
    return {
        "A_one_keisheng": [98567237, f0, f1, f2, f3],
        "B_keisheng_any_hand": [98567237, fillers[4], fillers[5],
                                fillers[6], fillers[7]],
        "C_keisheng_light_fiend": [98567237, lf, f0, f1, f2] if lf else
                                  [98567237, 96576187, f0, f1, f2],
        "D_keisheng_normal_summon_lf": [98567237, lf_n or 96576187, f0, f1, f2],
        "E_keisheng_self_special": [98567237, self_sp, f0, f1, f2],
        "F_keisheng_grave_effect": [98567237, gy, f0, f1, f2],
        "G_keisheng_independent_starter": [98567237, 28803166, f0, f1, f2],
        "H_keisheng_handtrap": [98567237, 14558127, f0, f1, f2],
        "I_keisheng_two_components": [98567237, 96576187, 97651498, f0, f1],
        "J_natural_five": [96576187, 97651498, 60764609, 28803166, 19000848],
    }
