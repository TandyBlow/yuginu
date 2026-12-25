"""Micro-benchmarks and stage rates for R25.5 performance report."""
import time
from collections import Counter

from experiments.circular_v2.r255 import deckbuild as DB, incremental as INC
from experiments.circular_v2.r255 import paths as P, planner as PL
from experiments.circular_v2.r255 import probability as PRB, semantics as SM
from experiments.circular_v2.r255 import support_index as SI, synthesize as SY


def _pool():
    raw = P.read_json(P.R254_OUT / "cross_archetype_pools.json")
    return [int(c["cid"]) for c in raw["pools"]["50"]["cards"]]


def probe(pool_stats=None):
    t0 = time.time()
    cids = _pool()[:100]
    SM.card_actions.cache_clear()
    t1 = time.time()
    n_act = sum(len(SM.card_actions(c)) for c in cids)
    sem_sec = time.time() - t1
    t2 = time.time()
    SI._scan.cache_clear()
    sup = SI.first_support({"type_groups": [{"mask": 1, "names": ["TYPE_MONSTER"],
                                             "all": False}],
                            "level_max": 1}, limit=2)
    sup_sec = time.time() - t2
    host = P.read_ydk(P.R23_DECKS / "vs.ydk")
    dc = Counter(int(x) for x in host["main"])
    t3 = time.time()
    evr, _ = PRB.eval_events(dc, {
        "any": lambda h, t: sum(h.values()) >= 1,
        "fire": lambda h, t: any(h.get(c, 0) for c in list(dc)[:12])},
        set(list(dc)[:12]), 5)
    prob_sec = time.time() - t3
    t4 = time.time()
    for _ in range(200):
        INC.incremental(host, {"38339996": 1, "64612053": 1}, {})
    inc_sec = time.time() - t4
    t5 = time.time()
    r = PL.plan_from_start([82738277], [82738277, 28201945], {
        "max_depth": 3, "max_states": 80, "max_plans": 4, "target_cap": 2})
    plan_sec = time.time() - t5
    ver = []
    for p in (r.get("plans") or ())[:3]:
        if len(p.get("steps") or ()) >= 2:
            v = SY.verify_plan(p)
            ver.append({"level": v["level"], "status": v["status"],
                        "ok": v["ok"]})
    t6 = time.time()
    for p in (r.get("plans") or ())[:1]:
        if len(p.get("steps") or ()) >= 2:
            SY.verify_plan(p)
    engine_one_sec = time.time() - t6
    rates = {}
    if pool_stats:
        for k in ("50", "100", "200"):
            st = pool_stats.get(k) or pool_stats.get(int(k)) or {}
            tot = st.get("total") or {}
            rates[str(k)] = {
                "candidates": st.get("candidate_total"),
                "raw_candidates": st.get("raw_candidate_total"),
                "plan_attempted": tot.get("plan_attempted"),
                "plan_generating": tot.get("plan_generating"),
                "engine_attempted": tot.get("engine_attempted"),
                "engine_executed": tot.get("engine_executed"),
                "engine_verified": tot.get("engine_verified"),
                "counterfactual_confirmed": tot.get("counterfactual_confirmed"),
                "engine_failed": tot.get("engine_failed"),
                "budget_exhausted": tot.get("budget_exhausted"),
                "not_attempted": tot.get("not_attempted"),
                "plan_gen_rate": _ratio(tot.get("plan_generating"),
                                        tot.get("plan_attempted")),
                "engine_exec_ratio": _ratio(tot.get("engine_executed"),
                                            tot.get("engine_attempted")),
                "engine_ok_rate": _ratio(tot.get("engine_verified"),
                                         tot.get("engine_attempted")),
                "timing_sec": st.get("timing_sec"),
                "regen_sec": (st.get("regenerated") or {}).get("regen_sec"),
                "sampling": st.get("sampling"),
            }
    return {
        "schema": "r255_perf_probe_v1",
        "total_probe_sec": round(time.time() - t0, 2),
        "per_card_semantics": {
            "cards": len(cids), "actions": n_act,
            "total_sec": round(sem_sec, 3),
            "ms_per_card": round(1000 * sem_sec / max(1, len(cids)), 2)},
        "support_scan": {"sample": sup, "first_call_sec": round(sup_sec, 3),
                         "cache_info": SI._scan.cache_info()._asdict()},
        "probability": {"events": list(evr), "deck": "vs.ydk",
                        "sec": round(prob_sec, 3)},
        "incremental_200_calls_sec": round(inc_sec, 3),
        "plan_sample": {"plans": len(r.get("plans") or ()),
                        "expanded": r.get("expanded"),
                        "sec": round(plan_sec, 3)},
        "engine_verify_sample": {"results": ver,
                                 "one_replay_sec": round(engine_one_sec, 3)},
        "semantics_cache_info": SM.card_actions.cache_info()._asdict(),
        "pool_rates": rates,
        "neutral_fillers": len(DB.neutral_fillers()),
    }


def _ratio(a, b):
    try:
        return round(float(a or 0) / float(b), 4) if b else None
    except Exception:
        return None
