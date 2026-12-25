"""Corrected validation of R25.4 frozen cross-archetype candidate pools."""
import time
from collections import Counter

from experiments.circular_v2.r255 import counterfactual as CF, model as M
from experiments.circular_v2.r255 import paths as P, pool_stages as ST
from experiments.circular_v2.r255 import synthesize as SY
from .pool_validate_parts import (_engine_budget_recorder, _frozen,
                                  _plan_attempt, frozen_legacy_stats,
                                  regenerate)

def validate_pool(pool_key, opts=None, regenerate_candidates=True):
    o = dict({"plan_strata_n": None, "plan_time_budget": 300.0,
              "engine_attempt_limit": 80, "counterfactual_limit": 20,
              "per_candidate_plans": 2,
              "planner_opts": {"max_depth": 3, "max_states": 40,
                               "max_plans": 1, "target_cap": 2,
                               "allow_support": True}}, **(opts or {}))
    t0 = time.time()
    pools, results = _frozen()
    pool_rec = pools["pools"][str(pool_key)]
    frozen = results[str(pool_key)]
    legacy = frozen_legacy_stats(frozen)
    regen = None
    if regenerate_candidates:
        regen = regenerate(pool_rec)
        cands = regen["deduped"]
        regen_meta = {k: v for k, v in regen.items() if k != "deduped"}
    else:
        cands = frozen["candidates"]
        regen_meta = None
    cheap = []
    for c in cands:
        sem = ST.semantic_compile(c)
        cheap.append({
            "cand": c, "source": ST.source_of(c), "sem": sem,
            "compilable": ST.compilable_req(c, sem),
            "status": ("semantic_unsupported" if not sem.get("supported")
                       else "candidate")})
    by_source = {}
    for x in cheap:
        st = by_source.setdefault(x["source"], Counter(
            {"deduped": 0, "semantic_supported": 0, "semantic_unsupported": 0,
             "compilable_resource_req": 0, "plan_attempted": 0,
             "plan_generating": 0, "plan_failed": 0, "engine_attempted": 0,
             "engine_executed": 0, "engine_verified": 0,
             "counterfactual_confirmed": 0, "engine_failed": 0,
             "not_attempted": 0, "budget_exhausted": 0}))
        st["deduped"] += 1
        st["semantic_supported" if x["sem"].get("supported")
           else "semantic_unsupported"] += 1
        if x["compilable"]:
            st["compilable_resource_req"] += 1
    ordered = ST.order_candidates([x["cand"] for x in cheap], seed=255)
    # map back preserving candidate identity by object id
    obj_to_rec = {id(x["cand"]): x for x in cheap}
    plan_t0 = time.time()
    strata_counter = Counter()
    plans_attempted = 0
    engine_budget = _engine_budget_recorder(o["engine_attempt_limit"])
    cf_budget = _engine_budget_recorder(o["counterfactual_limit"])
    verified_tactics, candidate_log = [], []
    for cand in ordered:
        rec = obj_to_rec[id(cand)]
        src = rec["source"]
        st = by_source[src]
        if not rec["sem"].get("supported"):
            continue
        if o["plan_strata_n"] is not None and \
                strata_counter[src] >= int(o["plan_strata_n"]):
            st["not_attempted"] += 1
            rec["status"] = "not_attempted"
            continue
        if time.time() - plan_t0 > float(o["plan_time_budget"]):
            st["budget_exhausted"] += 1
            rec["status"] = "budget_exhausted"
            continue
        strata_counter[src] += 1
        st["plan_attempted"] += 1
        plans_attempted += 1
        pa = _plan_attempt(cand, o, o["planner_opts"])
        rec["plan_result"] = pa
        log = {"cards": cand.get("cards"), "source": src,
               "path": cand.get("path"), "kind": cand.get("kind"),
               "relation": cand.get("relation"),
               "plans_found": len(pa["plans"]),
               "reason": pa["reason"], "engine": []}
        if not pa["plans"]:
            rec["status"] = "plan_failed"
            st["plan_failed"] += 1
            candidate_log.append(log)
            continue
        rec["status"] = "plan"
        st["plan_generating"] += 1
        for plan in pa["plans"][:int(o["per_candidate_plans"])]:
            if engine_budget["used"] >= engine_budget["limit"]:
                engine_budget["exhausted"] = True
                st["budget_exhausted"] += 1
                log["engine"].append({"status": "budget_exhausted"})
                continue
            engine_budget["used"] += 1
            st["engine_attempted"] += 1
            v = SY.verify_plan(plan)
            er = {"level": v["level"], "status": v["status"],
                  "failure": v["failure"],
                  "plan": plan,
                  "checks": (v.get("tactic") or {}).get("engine", {}).get(
                      "checks") if (v.get("tactic") or {}).get("engine") else
                  None}
            if v["level"] == "T4":
                st["engine_executed"] += 1
            if v["ok"]:
                st["engine_verified"] += 1
                er["level_label"] = M.STATUS.get("engine_verified")
                cf = None
                if cf_budget["used"] < cf_budget["limit"]:
                    cf_budget["used"] += 1
                    cf = CF.counterfactual_suite(v)
                    if cf.get("confirmed"):
                        st["counterfactual_confirmed"] += 1
                        er["counterfactual"] = cf
                        v["tactic"]["level"] = "T6"
                        v["tactic"]["status"] = "counterfactual_confirmed"
                    else:
                        er["counterfactual"] = cf
                else:
                    cf_budget["exhausted"] = True
                verified_tactics.append({
                    "cards": plan.get("cards"),
                    "source": src, "path": cand.get("path"),
                    "kind": cand.get("kind"),
                    "relation": cand.get("relation"),
                    "plan": plan, "tactic": v["tactic"],
                    "counterfactual": cf,
                    "engine_checks": er["checks"],
                })
                er["counterfactual_confirmed"] = bool(
                    cf and cf.get("confirmed"))
            else:
                st["engine_failed"] += 1
            log["engine"].append(er)
        candidate_log.append(log)
    total = Counter()
    for st in by_source.values():
        total.update(st)
    stats = {
        "schema": "r255_pool_validation_v1",
        "pool_size": int(pool_key),
        "pool_sha256": pool_rec.get("sha256_cids"),
        "seed": 255,
        "legacy_r254": legacy,
        "regenerated": regen_meta,
        "candidate_total": len(cands),
        "raw_candidate_total": regen_meta.get("raw_count") if regen_meta else None,
        "raw_builder_counts": regen_meta.get("builder_counts") if regen_meta else None,
        "by_source": {k: dict(v) for k, v in sorted(by_source.items())},
        "total": dict(total),
        "attempted_candidates": plans_attempted,
        "engine_budget": engine_budget,
        "counterfactual_budget": cf_budget,
        "verified_tactics": verified_tactics,
        "candidate_log": candidate_log,
        "timing_sec": round(time.time() - t0, 2),
        "sampling": ("complete_semantic_supported_coverage"
                     if o["plan_strata_n"] is None else
                     "stratified_by_source_n=%d" % int(o["plan_strata_n"])),
    }
    return stats
