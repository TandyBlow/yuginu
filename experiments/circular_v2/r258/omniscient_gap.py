"""P0/P1 vs P2 omniscient choice gap on multi-option real windows."""
import time

from experiments.circular_v2.r258 import branch_util as BU
from experiments.circular_v2.r258 import env_probe_util as U
from experiments.circular_v2.r258 import opp_samples as OS, paths as P
from experiments.circular_v2.r258 import public_policy as PP, routes as RT
from experiments.circular_v2.r18 import info as INFO

HAND_WATCH = (14558127, 23434538, 10045474, 97268402)


def run_gap(env="yaosheng", n_samples=8, seed0=94000, max_scan=40):
    t0 = time.perf_counter()
    samples = OS.natural_samples(env, n=max_scan, seed0=seed0)
    rows = []
    for s in samples[:max_scan]:
        hand = list(HAND_WATCH) + [U.NORMAL_FILLER]
        spec = OS.spec_for(s, hand, U.our_deck(), U.our_extra(env))
        route = RT.drive_route(spec, watch_cids=HAND_WATCH,
                               record_all_windows=True, collect_actions=True)
        for w in route["windows"]:
            cids = sorted({cid for cid in HAND_WATCH for c in
                           (w.get("watch_hit_labels") or ())
                           if f"c{int(cid)}" in str(c)})
            if len(cids) < 2:
                continue
            r = BU.open_at_window(spec, route["actions"], w["prefix_len"])
            try:
                snap = r.snapshot2()
                viewer = int(spec.get("self_player", 0))
                pub = INFO.public_observation(snap, viewer)
                legal = [{"label": lab} for lab in w["legal_labels"]]
                ctx = w.get("context")
                c0, i0 = PP.p0_choose(w["prompt"], legal, pub, viewer, ctx)
                c1, i1 = PP.p1_choose(w["prompt"], legal, pub, viewer, ctx)
                c2, i2 = PP.p2_choose(w["prompt"], legal, pub, viewer,
                                      s["hand"], ctx)
                alt = list(samples[(len(rows) + 1) % len(samples)]["hand"])
                ctl = PP.public_control(snap, viewer, w["prompt"], legal,
                                        alt, ctx)
                rows.append({
                    "seed": s["seed"], "step": w["step"],
                    "prompt": w["prompt"], "watch_cids": cids,
                    "legal_labels": w["legal_labels"],
                    "p0_choice": c0, "p1_choice": c1, "p2_choice": c2,
                    "p0_info": i0, "p1_info": i1, "p2_info": i2,
                    "p0_eq_p1": c0 == c1,
                    "p2_eq_p0": c2 == c0, "p2_eq_p1": c2 == c1,
                    "p2_differs": c2 != c0 and c2 != c1,
                    "public_control": ctl,
                })
            finally:
                r.close()
            if len(rows) >= int(n_samples):
                break
        if len(rows) >= int(n_samples):
            break
    return {"schema": "r258_omniscient_gap_v1", "env": env,
            "n_windows": len(rows), "seed0": seed0, "max_scan": max_scan,
            "p0_eq_p1": sum(1 for r in rows if r["p0_eq_p1"]),
            "p2_differs": sum(1 for r in rows if r["p2_differs"]),
            "digest_equal": sum(1 for r in rows
                                if r["public_control"]["public_digest_equal"]),
            "p0_agree_hidden": sum(1 for r in rows
                                   if r["public_control"]["p0_agree"]),
            "p1_agree_hidden": sum(1 for r in rows
                                   if r["public_control"]["p1_agree"]),
            "rows": rows,
            "elapsed_s": round(time.perf_counter() - t0, 2)}


def run_all(envs=("yaosheng", "zhanji")):
    return {env: run_gap(env) for env in envs}
