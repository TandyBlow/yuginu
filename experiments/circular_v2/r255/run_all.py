"""Assemble R25.5 outputs from experiment runs and write deliverables."""
import time

from experiments.circular_v2.r255 import deliverables as DL
from experiments.circular_v2.r255 import experiments_a as EA
from experiments.circular_v2.r255 import experiments_b as EB
from experiments.circular_v2.r255 import experiments_c as EC
from experiments.circular_v2.r255 import freeze as FZ, paths as P
from experiments.circular_v2.r255 import performance_probe as PP


def _load_or_make():
    pa, pb, pc = (P.OUT / "experiment_a.json",
                  P.OUT / "experiment_b.json",
                  P.OUT / "experiment_c.json")
    if pa.exists():
        a = P.read_json(pa)
    else:
        a1 = EA.run_a1()
        a = {"schema": "r255_exp_a_v1", "a1": a1, "a2": EA.run_a2()}
        base = next((v for v in a1.get("verified") or ()
                     if v.get("plan") and
                     len(v["plan"].get("steps") or ()) >= 2), None)
        a["a5"] = EA.run_a5(base) if base else None
        P.write_json(pa, a)
    if pb.exists():
        b = P.read_json(pb)
    else:
        b = EB.run_b()
        P.write_json(pb, b)
    if pc.exists():
        c = P.read_json(pc)
    else:
        c = EC.run_c()
        P.write_json(pc, c)
    return a, b, c


def main():
    t0 = time.time()
    freeze = FZ.build_manifest()
    P.write_json(P.OUT / "freeze_manifest.json", freeze)
    a, b, c = _load_or_make()
    db = DL.build_tactics_db(a, b, c, c.get("mode_a") or {})
    P.write_json(P.OUT / "tactics_db.json", db)
    host_vs = P.read_ydk(P.R23_DECKS / "vs.ydk")
    inc = DL.incremental_suite(db, host_vs)
    inc["a5"] = a.get("a5")
    inc["b_hosts"] = b.get("hosts")
    inc["b_copy_vectors"] = b.get("copy_vectors")
    inc["b_reveal"] = b.get("reveal")
    P.write_json(P.OUT / "incremental_experiments.json", inc)
    joint = DL.joint_suite(db, host_vs)
    comp = DL.compression_suite(db, host_vs)
    P.write_json(P.OUT / "joint_compression.json",
                 {"schema": "r255_joint_compression_v1", "joint": joint,
                  "compression": comp})
    P.write_json(P.OUT / "engine_replays.json", DL.engine_replays(db))
    probe = PP.probe(c.get("pools"))
    perf = {
        "schema": "r255_performance_v1",
        "total_run_sec": round(time.time() - t0, 2),
        "experiment_a_timing": {
            "a1_sec": (a.get("a1") or {}).get("timing_sec"),
            "a2_sec": (a.get("a2") or {}).get("timing_sec"),
            "a1_engine_attempts": (a.get("a1") or {}).get("engine_attempts"),
            "a1_evaluated_targets": (a.get("a1") or {}).get("evaluated_targets")},
        "experiment_b_timing": {
            "total_sec": b.get("timing_sec"),
            "discovery_sec": (b.get("discovery") or {}).get(
                "planner_timing_sec")},
        "experiment_c_timing": {k: (c.get("pools") or {}).get(k, {}).get(
            "timing_sec") for k in ("50", "100", "200")},
        "experiment_c_performance": c.get("performance"),
        "probe": probe,
        "cache_stats": EC.cache_stats(),
        "rss_kb": EC._rss_kb(),
    }
    P.write_json(P.OUT / "performance.json", perf)
    print("done", perf["total_run_sec"], "sec; db", db["n_entries"],
          "inc rows", len(inc["rows"]),
          "joint pairs", len(joint["pairs"]),
          "compression rows", len(comp["rows"]))
    return {"db": db, "incremental": inc, "joint": joint,
            "compression": comp, "performance": perf}


if __name__ == "__main__":
    main()
