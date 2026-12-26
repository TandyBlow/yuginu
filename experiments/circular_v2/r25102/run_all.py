"""Cold-start R25.10.2 experiment pipeline."""
import argparse
import json
import time
import traceback

from experiments.circular_v2.r25102 import paths as P

STEPS = [
    ("p0", "experiments.circular_v2.r25102.p0_audit", []),
    ("compare", "experiments.circular_v2.r25102.compare_routes",
     ["--workers", "{w}", "--expansions", "{cmp_exp}"]),
    ("counterfactual", "experiments.circular_v2.r25102.counterfactual",
     ["--workers", "{w}", "--expansions", "{cf_exp}", "--engine-verify"]),
    ("target_in_hand", "experiments.circular_v2.r25102.target_in_hand",
     ["--workers", "{w}"]),
    ("reallocation", "experiments.circular_v2.r25102.reallocation",
     ["--workers", "{w}"]),
    ("demand", "experiments.circular_v2.r25102.demand",
     ["--expansions", "9000", "--time-limit", "60", "--engine-verify"]),
    ("component_hands", "experiments.circular_v2.r25102.component_hands",
     ["--workers", "{w}", "--expansions", "{p5_exp}", "--time-limit", "1.0",
      "--route-cap", "1"]),
    ("interrupt", "experiments.circular_v2.r25102.interrupt",
     ["--workers", "{w}", "--expansions", "{int_exp}", "--time-limit", "10",
      "--rebuild-routes"]),
    ("brick", "experiments.circular_v2.r25102.brick",
     ["--workers", "{w}", "--expansions", "350", "--time-limit", "8"]),
    ("virtual", "experiments.circular_v2.r25102.virtual_validation", []),
    ("terminal_capability",
     "experiments.circular_v2.r25102.terminal_capability", []),
    ("count_prep", "experiments.circular_v2.r25102.count_prep",
     ["--workers", "{w}", "--expansions", "300", "--time-limit", "6"]),
    ("performance", "experiments.circular_v2.r25102.performance",
     ["--workers", "{w}"]),
    ("generalize", "experiments.circular_v2.r25102.generalize",
     ["--workers", "{w}", "--expansions", "260", "--time-limit", "7"]),
    ("roles", "experiments.circular_v2.r25102.roles", []),
    ("reports", "experiments.circular_v2.r25102.reports", []),
]


def _fmt(args, cfg):
    out = []
    for a in args:
        out.append(a.format(**cfg))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--cmp-exp", type=int, default=1000)
    ap.add_argument("--cf-exp", type=int, default=600)
    ap.add_argument("--p5-exp", type=int, default=70)
    ap.add_argument("--int-exp", type=int, default=450)
    ap.add_argument("--only", default="")
    args = ap.parse_args(argv)
    P.utf8_stdio()
    P.ensure()
    import importlib
    cfg = {"w": args.workers, "cmp_exp": args.cmp_exp,
           "cf_exp": args.cf_exp, "p5_exp": args.p5_exp,
           "int_exp": args.int_exp}
    only = [x.strip() for x in args.only.split(",") if x.strip()]
    manifest = {"started": time.strftime("%Y-%m-%d %H:%M:%S"),
                "config": cfg, "steps": []}
    t_all = time.time()
    failed = 0
    for name, modname, margs in STEPS:
        if only and name not in only:
            continue
        t0 = time.time()
        rec = {"step": name, "module": modname,
               "args": _fmt(margs, cfg)}
        try:
            mod = importlib.import_module(modname)
            rc = mod.main(rec["args"]) if hasattr(mod, "main") else 0
            rec["rc"] = 0 if rc is None else int(rc)
        except Exception as exc:
            rec["rc"] = 1
            rec["error"] = type(exc).__name__ + ":" + str(exc)
            rec["trace"] = traceback.format_exc()[-2000:]
            failed += 1
        rec["seconds"] = round(time.time() - t0, 2)
        manifest["steps"].append(rec)
        print(json.dumps({"step": name, "rc": rec["rc"],
                          "seconds": rec["seconds"]}, ensure_ascii=False),
              flush=True)
    manifest["seconds"] = round(time.time() - t_all, 2)
    manifest["failed"] = failed
    P.write_json("run_all_manifest.json", manifest)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
