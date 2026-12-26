"""P11 ablations: disable search components and compare outcomes."""
import hashlib
import random
import time

from experiments.circular_v2.r251 import cards as C

from . import build_core as BC, composition as CO, paths as P, recipes as RC
from . import tactic_discover as TD, universe as UN
from .discover_target import discover_target  # noqa

LINK_KINDS = {"A_supply", "B_cost_use", "C_event", "E_route_switch",
              "F_dead_card", "H_negative", "K_relay", "I_shared_extra"}


def _h(*parts):
    return hashlib.sha256(":".join(str(p) for p in parts).encode()).hexdigest()


def _pair_stats(tactics, index, kinds_filter=None, pairs=None):
    comp = CO.find_compositions(tactics, index=index, max_pairs=300)
    ps = pairs if pairs is not None else comp["pairs"]
    kinds = {}
    n_link = 0
    n_joint = 0
    n_multi = 0
    for p in ps:
        ks = [k for k in p["kinds"] if k != "G_lock_ok"]
        if kinds_filter is not None and not (set(ks) & kinds_filter):
            continue
        for k in p["kinds"]:
            kinds[k] = kinds.get(k, 0) + 1
        if set(ks) & LINK_KINDS:
            n_link += 1
        if (p.get("fset") or {}).get("has_joint_gain"):
            n_joint += 1
        if len(ks) >= 2:
            n_multi += 1
    return {"n_pairs": len(ps), "kind_counts": kinds,
            "n_linked_pairs": n_link, "n_joint_gain_pairs": n_joint,
            "n_multi_relation_pairs": n_multi}


def run_all(pool="mixed_100", seed=259):
    t0 = time.perf_counter()
    P.ensure(P.OUT / "experiments")
    idx = BC.load_index(pool)
    base_budget = {"max_starts": 16, "max_plans": 6, "max_verify": 12,
                   "max_universe": 48, "time_limit": 60.0,
                   "extra_max_verify": 4}
    base = BC.discover_pool(idx, target=None, seed=seed, **base_budget)
    tactics = base["tactics"]
    comp = CO.find_compositions(tactics, index=idx, max_pairs=300)
    rows = {}
    rows["baseline"] = {"n_tactics": len(tactics),
                        "stats": base["stats"], **_pair_stats(tactics, idx,
                                                               pairs=comp["pairs"])}
    vc = CO.verify_compositions(tactics, idx, pairs=comp["pairs"],
                               max_verify=8, seed=seed, counterfactual=False)
    rows["baseline"]["verified_composed"] = len(vc["verified"])
    rows["baseline"]["composed_by_kind"] = {}
    for r in vc["verified"]:
        rows["baseline"]["composed_by_kind"][r["kind"]] = \
            rows["baseline"]["composed_by_kind"].get(r["kind"], 0) + 1
    # no extra-deck connection
    d2 = BC.discover_pool(idx, target=None, seed=seed,
                          **dict(base_budget, extra_max_verify=0))
    rows["no_extra_connection"] = {
        "n_tactics": len(d2["tactics"]),
        "n_extra_tactics": sum(1 for t in d2["tactics"]
                               if t.get("extra_target")),
        "delta_tactics": len(d2["tactics"]) - len(tactics)}
    # no identity reuse / no cost-event relation (disable pair classes)
    rows["no_identity_reuse"] = _pair_stats(
        tactics, idx, kinds_filter=set(
            k for k in rows["baseline"]["kind_counts"] if k != "D_identity"))
    rows["no_cost_event_relation"] = _pair_stats(
        tactics, idx, kinds_filter=set(
            k for k in rows["baseline"]["kind_counts"]
            if k not in ("B_cost_use", "C_event", "K_relay")))
    # cross-theme vs same-theme pairs
    cross, same = [], []
    for p in comp["pairs"]:
        ta = next((t for t in tactics if t["id"] == p["a"]), None)
        tb = next((t for t in tactics if t["id"] == p["b"]), None)
        if ta is None or tb is None:
            continue
        sa = {s for c in (set(RC.tactic_req(ta)[0]) | RC.tactic_hand(ta))
              for s in C.setcodes(c)}
        sb = {s for c in (set(RC.tactic_req(tb)[0]) | RC.tactic_hand(tb))
              for s in C.setcodes(c)}
        if sa and sb and not (sa & sb):
            cross.append(p)
        else:
            same.append(p)
    rows["no_cross_theme"] = {
        "n_cross_pairs": len(cross), "n_same_pairs": len(same),
        "cross_joint_gain": sum(1 for p in cross
                                if (p.get("fset") or {}).get("has_joint_gain")),
        "same_joint_gain": sum(1 for p in same
                               if (p.get("fset") or {}).get("has_joint_gain")),
        "note": "disable cross-theme = drop cross pairs from composition"}
    # no backward planning (enabler-driven) on target 9396662
    tgt = 9396662
    back = discover_target(idx, tgt, max_starts=12, max_verify=10,
                              time_limit=50, seed=seed)
    fwd = TD.discover(idx, starts=[tgt], max_starts=1, max_plans=6,
                      max_verify=10, time_limit=50, seed=seed)
    rows["no_backward_planning"] = {
        "backward_n_verified": len(back.get("verified") or []),
        "backward_enablers": len(back.get("enablers") or []),
        "forward_starter_only_n_verified": len(fwd.get("verified") or []),
        "target": tgt}
    # no engine feedback / verification: static candidates vs verified
    st = base["stats"].get("discover") or {}
    rows["no_engine_feedback"] = {
        "static_candidates": st.get("n_candidates"),
        "engine_verified": len(tactics),
        "engine_failed": st.get("n_failed"),
        "note": "without engine verification all candidates would be kept; "
                "engine feedback filters/orders them"}
    # 3-component search (already run inside composition if any)
    tr = CO.find_triples(tactics, comp["effs"], idx)
    rows["no_three_component"] = {
        "triples_found": len(tr["triples"]),
        "triples_checked": tr["n_triples_checked"],
        "note": "disabling triple search loses these; "
                "if 0 then no triple gain in this pool"}
    # copy-count optimization vs fixed 1 copy
    core = RC.select_core(tactics, idx, limit=6, max_copies=3,
                          extra_limit=15, main_size=40)
    opt = RC.optimize_counts(idx, core, idx.main, main_size=40,
                             max_copies=3, seed=seed) if core else None
    if opt:
        m_opt = opt["chosen"]["metrics"]
        fixed = {c: 1 for c in opt["core_main"]}
        opt1 = RC.optimize_counts(idx, core, idx.main, main_size=40,
                                  max_copies=3, fixed_counts=fixed, seed=seed)
        m_1 = opt1["chosen"]["metrics"] if opt1 else None
        rows["no_copy_optimization"] = {
            "optimized_p_combo": round(m_opt["p_combo"], 4),
            "optimized_p_one_card": round(m_opt["p_one_card"], 4),
            "fixed_one_copy_p_combo": round(m_1["p_combo"], 4) if m_1 else None,
            "fixed_one_copy_p_one_card": round(m_1["p_one_card"], 4) if m_1 else None,
            "n_evals": opt["n_evals"]}
    else:
        rows["no_copy_optimization"] = {"note": "no core tactics in pool"}
    # random candidates, same budget
    rng = random.Random(seed * 31 + 7)
    n_starts = (base["stats"].get("discover") or {}).get("starts", 12)
    pool_main = [c for c in idx.main if idx.feat[c]["immediate"]]
    if len(pool_main) < n_starts:
        pool_main = list(idx.main)
    starts = rng.sample(pool_main, min(n_starts, len(pool_main)))
    rnd = TD.discover(idx, starts=starts, max_starts=len(starts),
                      max_plans=6, max_verify=12, time_limit=60, seed=seed)
    rnd_comp = CO.find_compositions(rnd.get("verified") or [], index=idx,
                                    max_pairs=300)
    rows["random_candidates_same_budget"] = {
        "n_verified": len(rnd.get("verified") or []),
        "n_failed": len(rnd.get("failed") or []),
        "stats": rnd.get("stats"),
        "n_joint_gain_pairs": sum(
            1 for p in rnd_comp["pairs"]
            if (p.get("fset") or {}).get("has_joint_gain")),
        "baseline_n_verified": len(tactics)}
    rows["elapsed_s"] = round(time.perf_counter() - t0, 2)
    doc = {"experiment": "P11_ablations", "pool": pool, "seed": seed,
           "rows": rows}
    P.write_json(P.OUT / "experiments" / "ablations.json", doc)
    print("ABL baseline tactics=%d; no_extra=%d; no_backward back=%d fwd=%d; "
          "triples=%d; elapsed=%.1fs" % (
              len(tactics), rows["no_extra_connection"]["n_tactics"],
              rows["no_backward_planning"]["backward_n_verified"],
              rows["no_backward_planning"]["forward_starter_only_n_verified"],
              rows["no_three_component"]["triples_found"], rows["elapsed_s"]),
          flush=True)
    return doc
