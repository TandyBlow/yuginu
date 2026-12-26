"""Two-handtrap joint interference experiments with executable order."""
import time
from collections import Counter

from experiments.circular_v2.r258 import branch as BR
from experiments.circular_v2.r258 import capability_pred as CP
from experiments.circular_v2.r258 import counterfactual as CF
from experiments.circular_v2.r258 import env_probe_util as U
from experiments.circular_v2.r258 import opp_samples as OS, paths as P, routes as RT

DEFAULT_PAIRS = (
    (14558127, 10045474), (14558127, 97268402), (14558127, 23434538),
    (23434538, 59438930), (14558127, 24508238), (10045474, 59438930),
    (14558127, 14558127),
)


def _obs_delta(pass_caps, branch_caps):
    p, b = pass_caps["predicates"], branch_caps["predicates"]
    return {k: int(bool(p.get(k))) - int(bool(b.get(k)))
            for k in CP.PREDICATES}


def _branch_rec(route, spec, w, cid, second=None):
    b = BR.execute_branch(spec, route["actions"], w["prefix_len"],
                          card_cid=cid, second_cid=second)
    if not b.get("ok"):
        return {"ok": False, "reason": b.get("reason"), "cid": cid,
                "second": second}
    cmp = CF.compare(route["final_state"], b, 0)
    return {
        "ok": True, "cid": cid, "second": second,
        "chosen": b.get("chosen"), "second_used": b.get("second_used"),
        "second_chosen": b.get("second_chosen"),
        "outcome": cmp["outcome"], "same_endboard": cmp["same_endboard"],
        "observed_lost": cmp["observed_lost"],
        "observed_gained": cmp["observed_gained"],
        "delta_G": {k: v["delta"] for k, v in cmp["delta_G"].items()},
        "interval": {k: v["interval"] for k, v in cmp["delta_G"].items()},
        "obs_delta": _obs_delta(cmp["pass_caps"], cmp["branch_caps"]),
        "fixed_route_status": b.get("fixed_route_status"),
        "replan_status": b.get("replan_status"),
        "mechanism": cmp["mechanism"],
    }


def _classify(a, b, ab, ba):
    def valid(x):
        return x.get("ok") and x.get("outcome") != "same_endboard"
    hard = [x for x in (a, b, ab, ba)
            if not x.get("ok") and x.get("reason") != "not_offered"]
    if hard:
        return "unknown_branch_error"
    if not a.get("ok") and not b.get("ok"):
        return "neither_offered"
    if not a.get("ok"):
        return "only_B_offered"
    if not b.get("ok"):
        return "only_A_offered"
    if not (ab.get("ok") and ba.get("ok")):
        return "sequence_not_executable"
    lost_ab = set(ab.get("observed_lost") or ())
    lost_ba = set(ba.get("observed_lost") or ())
    lost_a = set(a.get("observed_lost") or ())
    lost_b = set(b.get("observed_lost") or ())
    if ab.get("second_used") is False and ba.get("second_used") is False:
        return ("resource_competition_or_substitute"
                if valid(a) or valid(b) else "overlap_no_extra_effect")
    union = lost_a | lost_b
    extra = (lost_ab | lost_ba) - union
    if extra:
        return "complement_or_joint_breakthrough"
    if valid(ab) or valid(ba):
        return "overlap_or_substitute"
    return "no_detectable_joint_effect"


def run_synergy(env="yaosheng", pairs=DEFAULT_PAIRS, seeds_per_pair=3,
                max_windows=2, seed0=50000):
    t0 = time.perf_counter()
    samples = OS.natural_samples(env, n=seeds_per_pair, seed0=seed0)
    disc = OS.discover(env)["cards"]
    starters = [int(c) for c, v in disc.items() if v.get("starts")]
    out = []
    for a, b in pairs:
        hand = [int(a), int(b)] + [U.NORMAL_FILLER] * 3
        for s in samples:
            spec = OS.spec_for(s, hand, U.our_deck(include_rescue=False),
                               U.our_extra(env))
            route = RT.drive_route(spec, watch_cids=[a, b],
                                   record_all_windows=True,
                                   collect_actions=True)
            wins = [w for w in route["windows"]
                    if w.get("watch_hit_labels")][:max_windows]
            if not wins:
                out.append({"pair": [a, b], "seed": s["seed"],
                            "offered": False})
                continue
            for w in wins:
                rec = {"pair": [a, b], "duplicate": a == b,
                       "seed": s["seed"], "step": w["step"],
                       "prompt": w["prompt"],
                       "window_labels": w["legal_labels"],
                       "watch_labels": w["watch_hit_labels"],
                       "offered": True}
                rec["A"] = _branch_rec(route, spec, w, a)
                rec["B"] = _branch_rec(route, spec, w, b)
                rec["AB"] = _branch_rec(route, spec, w, a, second=b)
                rec["BA"] = _branch_rec(route, spec, w, b, second=a)
                rec["both_offered"] = bool(rec["A"].get("ok") and
                                           rec["B"].get("ok"))
                if all(rec[k].get("ok") for k in ("A", "B", "AB", "BA")):
                    ia = rec["AB"]["obs_delta"]
                    va = rec["A"]["obs_delta"]
                    vb = rec["B"]["obs_delta"]
                    rec["I_AB_observed"] = {
                        k: ia[k] - va[k] - vb[k] for k in CP.PREDICATES}
                    rec["second_used_AB"] = rec["AB"]["second_used"]
                    rec["second_used_BA"] = rec["BA"]["second_used"]
                    rec["classification"] = _classify(
                        rec["A"], rec["B"], rec["AB"], rec["BA"])
                else:
                    rec["classification"] = _classify(
                        rec["A"], rec["B"], rec["AB"], rec["BA"])
                out.append(rec)
    summary = Counter(r.get("classification", "not_offered") for r in out)
    return {
        "schema": "r258_synergy_v1", "env": env,
        "pairs": [list(p) for p in pairs], "seeds_per_pair": seeds_per_pair,
        "n_records": len(out), "n_windows": sum(1 for r in out if r.get("offered")),
        "n_both_offered": sum(1 for r in out if r.get("both_offered")),
        "classification_counts": dict(summary),
        "records": out,
        "elapsed_s": round(time.perf_counter() - t0, 2),
    }


def run_all(envs=("yaosheng", "zhanji")):
    return {env: run_synergy(env) for env in envs}
