"""Unified CLI for R20: python -m experiments.circular_v2.r20.run_r20 <cmd>."""
import argparse
import json
import sys

from ..r16 import decks
from . import paths


def _cmd_audit_r19(args):
    from . import repro_audit
    r = repro_audit.run()
    return {"manifest_ok": r["manifest"]["all_ok"],
            "extraction_affected": r["extraction_audit"]["affected_count"]}


def _cmd_audit_predictions(args):
    from . import audit_highbudget, audit_repro, audit_run
    scope = "all" if args.all else args.scope
    r = audit_run.run_audit(scope=scope, workers=args.workers,
                            force=args.force)
    if not args.no_high_budget:
        hb = audit_highbudget.run_high_budget(workers=args.workers,
                                              force=args.force)
        r["higher_budget"] = hb
    if not args.no_repro:
        r["b_reproducibility"] = audit_repro.run_repro(
            workers=args.workers, per_pair=2)
    return r


def _cmd_execute_tactic(args):
    from . import audit_common as AC
    from . import plan_runner
    AC.init_worker()
    st = AC.state()
    self_deck, opp_deck = args.self_deck, args.opp_deck
    if args.profile:
        from ..r19 import optimizer as O
        key = O.PROFILES[args.profile]["deck_key"]
        self_deck = self_deck or str(paths.ROOT / paths.DECKS[key])
        opp = "user_zhanji" if args.profile == "yaosheng" else "user_yaosheng"
        opp_deck = opp_deck or str(paths.ROOT / paths.DECKS[opp])
    spec, meta = AC.build_spec(self_deck, opp_deck, args.seed)
    plan = st["plans"].get(args.tactic)
    if plan is None:
        from . import plan_extract
        tactic = next((t for t in st["tactics"]
                       if t["tactic_id"] == args.tactic), None)
        if tactic is None:
            return {"error": f"unknown tactic {args.tactic}"}
        plan = plan_extract.build_plan(tactic, corpus=st["corpus"])
    r = plan_runner.run_plan(spec, plan, viewer=1, tier=args.tier,
                             repair_budget=args.repair_budget,
                             repair_time=args.repair_time,
                             information_mode=args.information_mode,
                             corpus=st["corpus"])
    return {k: v for k, v in r.items()
            if k not in ("route", "deepest_prefix")}


def _cmd_v_contribution(args):
    from . import v_contribution, v_empirical
    vs = v_contribution.run_v_static(profile=args.profile, workers=args.workers)
    emp = v_empirical.run_v_empirical(profile=args.profile,
                                      workers=args.workers)
    return {"static_rows": len(vs["rows"]), "empirical": emp}


def _cmd_all(args):
    from . import (audit_highbudget, audit_repro, audit_run, diagnosis,
                   discovery, evidence, interference_r20, iterate,
                   plan_repair, reports, repro_audit, v_contribution,
                   v_empirical, validate_r20)
    out = {}
    out["audit_r19"] = {"manifest_ok": repro_audit.run()["manifest"]["all_ok"]}
    out["audit_predictions"] = audit_run.run_audit(scope="all")
    out["higher_budget"] = audit_highbudget.run_high_budget()
    out["repro"] = {k: v for k, v in audit_repro.run_repro().items()
                    if k != "results"}
    out["diagnosis"] = diagnosis.build_diagnosis().get("zhanji_zero_summary")
    out["evidence"] = {"n": evidence.compute_evidence().get("n")}
    out["discovery"] = discovery.run_discovery()
    out["iteration"] = iterate.run_iteration()
    out["v_contribution"] = v_contribution.run_v_static()
    out["v_empirical"] = v_empirical.run_v_empirical()
    out["validation"] = {k: v for k, v in validate_r20.run_validation_r20().items()
                         if k != "records"}
    out["interference"] = interference_r20.run_interference()["summary"]
    out["repair"] = plan_repair.run_repair_study()["summary"]
    out["reports"] = reports.write_reports()
    return out


def build_parser():
    p = argparse.ArgumentParser(prog="run_r20")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("audit_r19")
    s.set_defaults(fn=_cmd_audit_r19)
    s = sub.add_parser("audit_predictions")
    s.add_argument("--scope", choices=("core", "all"), default="all")
    s.add_argument("--all", action="store_true")
    s.add_argument("--workers", type=int, default=14)
    s.add_argument("--force", action="store_true")
    s.add_argument("--no-high-budget", action="store_true")
    s.add_argument("--no-repro", action="store_true")
    s.set_defaults(fn=_cmd_audit_predictions)
    s = sub.add_parser("execute_tactic")
    s.add_argument("--tactic", required=True)
    s.add_argument("--profile", choices=("yaosheng", "zhanji"))
    s.add_argument("--self-deck")
    s.add_argument("--opp-deck")
    s.add_argument("--seed", type=int, default=5001)
    s.add_argument("--tier", default="T1")
    s.add_argument("--repair-budget", type=int, default=0)
    s.add_argument("--repair-time", type=float, default=3.0)
    s.add_argument("--information-mode", default="public_info")
    s.set_defaults(fn=_cmd_execute_tactic)
    s = sub.add_parser("repair_plan")
    s.add_argument("--workers", type=int, default=6)
    s.set_defaults(fn=lambda a: __import__(
        "experiments.circular_v2.r20.plan_repair", fromlist=["x"]
    ).run_repair_study(workers=a.workers))
    s = sub.add_parser("discover_tactics")
    s.add_argument("--workers", type=int, default=14)
    s.add_argument("--n-per-strategy", type=int, default=20)
    s.set_defaults(fn=lambda a: __import__(
        "experiments.circular_v2.r20.discovery", fromlist=["x"]
    ).run_discovery(workers=a.workers, n_per_strategy=a.n_per_strategy))
    s = sub.add_parser("optimize_deck")
    s.add_argument("--workers", type=int, default=14)
    s.add_argument("--opt-workers", type=int, default=6)
    s.add_argument("--rounds", type=int, default=3)
    s.add_argument("--max-rounds", type=int, default=2)
    s.set_defaults(fn=lambda a: __import__(
        "experiments.circular_v2.r20.iterate", fromlist=["x"]
    ).run_iteration(workers=a.workers, opt_workers=a.opt_workers,
                    rounds=a.rounds, max_rounds=a.max_rounds))
    s = sub.add_parser("v_contribution")
    s.add_argument("--profile", default="yaosheng")
    s.add_argument("--workers", type=int, default=14)
    s.set_defaults(fn=_cmd_v_contribution)
    s = sub.add_parser("validate_deck")
    s.add_argument("--workers", type=int, default=18)
    s.add_argument("--samples-core", type=int, default=100)
    s.add_argument("--samples-ext", type=int, default=50)
    s.add_argument("--no-sensitivity", action="store_true")
    s.set_defaults(fn=lambda a: __import__(
        "experiments.circular_v2.r20.validate_r20", fromlist=["x"]
    ).run_validation_r20(samples_core=a.samples_core,
                         samples_ext=a.samples_ext,
                         workers=a.workers,
                         sensitivity=not a.no_sensitivity))
    s = sub.add_parser("interference")
    s.add_argument("--workers", type=int, default=7)
    s.set_defaults(fn=lambda a: __import__(
        "experiments.circular_v2.r20.interference_r20", fromlist=["x"]
    ).run_interference(workers=a.workers))
    for name in ("diagnose", "evidence", "report"):
        s = sub.add_parser(name)
        s.set_defaults(fn=lambda a, n=name: _cmd_simple(n))
    s = sub.add_parser("all")
    s.set_defaults(fn=_cmd_all)
    return p


def _cmd_simple(name):
    if name == "diagnose":
        from . import diagnosis
        return diagnosis.build_diagnosis()
    if name == "evidence":
        from . import evidence
        return evidence.compute_evidence()
    from . import reports
    return reports.write_reports()


def main(argv=None):
    a = build_parser().parse_args(argv)
    res = a.fn(a)
    print(json.dumps(res, ensure_ascii=False, indent=1, default=str)[:12000])
    return 0


if __name__ == "__main__":
    sys.exit(main())
