"""Virtual-card experiments A-H: solver vs independent toy oracle + asserts."""
import time

from experiments.circular_v2.r231.patch_locks import _normal_slots

from . import conflicts as CF
from . import counterfactual as CFT
from . import model as MD
from . import patch_r24 as P24
from . import paths
from . import predicates as PR
from . import solver as SV
from . import toy as T
from . import toy_state as TS
from . import virtual_cards as VC
from . import virtual_scenarios as VS

C = VC.CIDS


def _norm_locks(locks):
    out = []
    for x in locks:
        k = x.get("kind") if isinstance(x, dict) else x
        out.append("cannot_special_summon" if k == "no_extra" else k)
    return tuple(sorted(out))


def _solver_sig(st):
    return (
        tuple(sorted(x["cid"] for x in st.mzone + st.emz
                     if not x.get("token") and x["cid"] > 0)),
        tuple(sorted(x["cid"] for x in st.hand if x["cid"] > 0)),
        tuple(sorted(x["cid"] for x in st.grave if x["cid"] > 0)),
        tuple(sorted(x["cid"] for x in st.szone if x["cid"] > 0)),
        int(st.normal_used), _normal_slots(st) > 0, _norm_locks(st.locks),
        bool(P24.terminal_resources_emz(st)),
        bool(st.flags.get("extra_summoned")))


def _toy_terminal(st):
    return (any(TS.DEFS[c].get("terminal") for _, c in st.field)
            or any(c == C["TERM_TRAP"] for _, c in st.szone))


def _toy_sig(st):
    return (
        tuple(sorted(c for _, c in st.field)),
        tuple(sorted(c for _, c in st.hand)),
        tuple(sorted(c for _, c in st.grave)),
        tuple(sorted(c for _, c in st.szone)),
        int(st.normal_used), T.normal_slots(st) > 0, _norm_locks(st.locks),
        _toy_terminal(st), st.extra_used > 0)


def _run_scenario(sc, depth=4, budget=100):
    main, extra = list(sc["deck_main"]), list(sc["extra"])
    deck = VC.deck(main, extra)
    st = MD.build_state(deck, sc["hand"])
    if sc["opp_window"]:
        st.opp["mzone"].append(st.new_inst(C["BODY"], prov="opp",
                                           faceup=True))
    sv = SV.Solver(choice_cap=2)
    res = sv.dfs(st, depth=depth, budget=budget)
    recs = [r for r in res["records"] if not r.get("path_stochastic")]
    ssigs = {_solver_sig(r["state"]) for r in recs}
    t0 = T.start(main, sc["hand"], extra, sc["opp_window"])
    tres = T.reach(t0, depth=depth, budget=budget)
    tsigs = {_toy_sig(s) for s in tres["states"]}
    conf = CF.analyze(st, solver=sv)
    out = {
        "id": sc["id"], "group": sc["group"], "desc": sc["desc"],
        "hand": sc["hand"], "oracle": bool(sc["oracle"]),
        "oracle_match": ssigs == tsigs,
        "solver_sigs": len(ssigs), "toy_sigs": len(tsigs),
        "solver_only_sigs": [str(x) for x in list(ssigs - tsigs)[:3]],
        "toy_only_sigs": [str(x) for x in list(tsigs - ssigs)[:3]],
        "solver_nodes": res["nodes"], "toy_nodes": tres["nodes"],
        "solver_truncated": res["truncated"],
        "toy_truncated": tres["truncated"],
        "conflict_types": sorted(conf["by_type"]),
        "conflicts": [{"type": x["type"], "resource": x["contested_resource"],
                       "genuine": x["genuine_incompatibility"],
                       "reorder": x["avoidable_by_reorder"]}
                      for x in conf["conflicts"]],
        "max_field": max((sum(1 for x in r["state"].mzone + r["state"].emz
                              if not x.get("token") and x["cid"] > 0)
                          for r in recs), default=0),
        "terminal_reachable": any(PR.terminal_interaction(r["state"])
                                  for r in recs),
        "extra_summon_reachable": any(
            bool(r["state"].flags.get("extra_summoned")) for r in recs),
        "trace_cid_sets": [
            sorted({a.get("cid") for a in (r.get("actions") or [])
                    if a.get("cid")})
            for r in recs],
        "grave_sets": [[x["cid"] for x in r["state"].grave]
                       for r in recs],
        "toy_distinct_outcomes": len(tsigs),
        "counterfactual": None,
    }
    if sc.get("cf"):
        cf = CFT.analyze_hand(deck, sc["hand"], depth=3, budget=60,
                              choice_cap=1)
        out["counterfactual"] = {
            "minimal_winning": cf["minimal_winning"],
            "shapley_cap": cf["shapley"]["cap_count"],
            "negative_deltas": cf["negative_deltas"],
            "cache_hits": cf["cache_hits"]}
    return out


def _check(sc, out):
    exp = sc.get("expect") or {}
    res = {}
    ct = set(out["conflict_types"])
    if "conflicts" in exp:
        res["conflicts"] = all(t in ct for t in exp["conflicts"])
    if "no_conflicts" in exp:
        res["no_conflicts"] = all(t not in ct for t in exp["no_conflicts"])
    if sc.get("oracle"):
        res["oracle"] = out["oracle_match"]
    if "max_field_at_least" in exp:
        res["max_field"] = out["max_field"] >= exp["max_field_at_least"]
    if "terminal_reachable" in exp:
        res["terminal"] = (out["terminal_reachable"] ==
                           exp["terminal_reachable"])
    if "trace_has" in exp:
        need = exp["trace_has"]
        res["trace_has"] = any(all(c in t for c in need)
                               for t in out["trace_cid_sets"])
    if "grave_contains" in exp:
        need = exp["grave_contains"]
        res["grave_contains"] = any(all(c in g for c in need)
                                    for g in out["grave_sets"])
    if "extra_summon_reachable" in exp:
        res["extra_summon"] = (out["extra_summon_reachable"] ==
                               exp["extra_summon_reachable"])
    if "minimal_contains" in exp and out.get("counterfactual"):
        mw = out["counterfactual"]["minimal_winning"]
        ok = True
        for pred, wins in exp["minimal_contains"].items():
            have = [sorted(x) for x in mw.get(pred, [])]
            ok = ok and all(sorted(w) in have for w in wins)
        res["minimal"] = ok
    if "toy_outcomes_ge" in exp:
        res["toy_outcomes"] = (out["toy_distinct_outcomes"] >=
                               exp["toy_outcomes_ge"])
    return res


def run(depth=4, budget=100):
    t0 = time.perf_counter()
    VC.register()
    rows, passed_all = [], True
    try:
        for sc in VS.scenarios():
            out = _run_scenario(sc, depth=depth, budget=budget)
            checks = _check(sc, out)
            out["checks"] = checks
            out["passed"] = all(checks.values()) if checks else None
            if out["passed"] is False:
                passed_all = False
            rows.append(out)
    finally:
        VC.cleanup()
    out = {"schema": "r24_virtual_experiments_v1", "depth": depth,
           "budget": budget, "scenarios": rows,
           "stats": {
               "scenarios": len(rows),
               "oracle_checked": sum(1 for r in rows if r["oracle"]),
               "oracle_matched": sum(1 for r in rows
                                     if r["oracle"] and r["oracle_match"]),
               "assertions_passed": sum(1 for r in rows
                                        if r["passed"] is not False),
               "assertions_failed": sum(1 for r in rows
                                        if r["passed"] is False)},
           "all_passed": passed_all,
           "elapsed_s": round(time.perf_counter() - t0, 3)}
    paths.write_json(paths.OUT / "virtual_experiments_r24.json", out)
    return out


if __name__ == "__main__":
    d = run()
    for r in d["scenarios"]:
        bad = {k: v for k, v in r["checks"].items() if not v}
        print(r["id"], "ok" if r["passed"] is not False else "FAIL",
              "oracle", r["oracle_match"], "sigs", r["solver_sigs"],
              r["toy_sigs"], "conflicts", r["conflict_types"],
              "fail", bad or "")
        if not r["oracle_match"] and r["oracle"]:
            print("   s-t", r["solver_only_sigs"][:1])
            print("   t-s", r["toy_only_sigs"][:1])
    print(d["stats"], d["elapsed_s"])
