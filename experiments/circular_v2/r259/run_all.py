"""CLI: run R25.9 pipeline steps (pools, experiments, acceptance, reports)."""
import argparse
import json
import time

from . import paths as P


def _step_pools(seed=259):
    from . import mixed_pools as MP
    docs = MP.ensure_all(seed=seed)
    return {"pools": [d["name"] for d in docs],
            "isolation": [MP.isolation_check(d["name"]) for d in docs]}


def _step_a(seed=259):
    from . import exp_known as E
    return E.run_all(seed=seed)["summary"]


def _step_b(seed=259):
    from . import exp_mixed as E
    return E.run_all(seed=seed)


def _step_c(seed=259):
    from . import exp_target as E
    return E.run_all(seed=seed)["rows"]


def _step_e(seed=259):
    from . import exp_unknown as E
    r = E.run_all(seed=seed)
    return {k: r[k] for k in ("n_verified", "novelty_counts", "elapsed_s")}


def _step_decks(seed=259):
    from . import exp_decks as E
    return E.run_all(seed=seed)["summary"]


def _step_joint(seed=259):
    from . import exp_joint as E
    r = E.run_all(seed=seed)
    return {"composed_verified": len(r["composed_verified"]),
            "triples": len(r["triples_found"]),
            "loop": len(r["foolish_loop"]["loops"]),
            "shared": len(r["shared_material_extra"].get("verified") or []),
            "relay": r["relay_probe"]["engine_verification"]}


def _step_accept(seed=259):
    from . import acceptance as E
    rows = E.run_all(seed=seed)
    return [{"deck": r.get("deck"), "baseline": r.get("baseline"),
             "ok": r.get("ok", True)} for r in rows]


def _step_interf(seed=259):
    from . import interference as E
    r = E.run_all()
    return {k: v.get("engine_verification") for k, v in r["probes"].items()
            if "engine_verification" in v}


def _step_abl(seed=259):
    from . import ablations as E
    r = E.run_all(seed=seed)
    return {k: (v.get("n_tactics") if isinstance(v, dict) else v)
            for k, v in r["rows"].items() if k != "elapsed_s"}


def _step_perf(seed=259):
    from . import perf as E
    r = E.run_all(seed=seed)
    return {"elapsed_s": r.get("elapsed_s"),
            "mp_speedup": r["multiprocess"]["speedup"]}


def _step_audit(seed=259):
    from . import audit_isolation as A
    return A.run_all()


def _step_reports(seed=259):
    from . import report_decks as R
    return R.write_all()


STEPS = [("pools", _step_pools), ("a_known", _step_a),
         ("b_mixed", _step_b), ("c_targets", _step_c),
         ("e_unknown", _step_e), ("decks", _step_decks),
         ("d_joint", _step_joint), ("acceptance", _step_accept),
         ("interference", _step_interf), ("ablations", _step_abl),
         ("perf", _step_perf), ("audit", _step_audit),
         ("reports", _step_reports)]


def run(steps=None, seed=259):
    P.ensure(P.OUT / "experiments")
    out = {"seed": seed, "started": time.strftime("%Y-%m-%d %H:%M:%S"),
           "steps": {}}
    for name, fn in STEPS:
        if steps and name not in steps:
            continue
        t = time.perf_counter()
        try:
            res = fn(seed=seed)
            out["steps"][name] = {"ok": True, "s": round(time.perf_counter() - t, 1),
                                  "brief": res if isinstance(res, (dict, list, str, int, float)) else str(res)[:200]}
            print("OK   %-14s %.1fs" % (name, out["steps"][name]["s"]),
                  flush=True)
        except Exception as exc:
            out["steps"][name] = {"ok": False, "s": round(time.perf_counter() - t, 1),
                                  "error": type(exc).__name__ + ":" + str(exc)}
            print("FAIL %-14s %s" % (name, out["steps"][name]["error"]),
                  flush=True)
    out["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
    P.write_json(P.OUT / "experiments" / "run_all_last.json", out)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="R25.9 full pipeline")
    ap.add_argument("--seed", type=int, default=259)
    ap.add_argument("--steps", default=None,
                    help="comma separated subset of steps")
    args = ap.parse_args(argv)
    steps = set(args.steps.split(",")) if args.steps else None
    P.utf8_stdio()
    res = run(steps=steps, seed=args.seed)
    print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "brief"}
                      for k, v in res["steps"].items()},
                     ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
