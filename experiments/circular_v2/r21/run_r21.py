"""Unified CLI for R21 experiments."""
import json
import sys


def _delegate(modname, argv):
    import importlib
    mod = importlib.import_module(f"experiments.circular_v2.r21.{modname}")
    return mod.main(argv) if hasattr(mod, "main") else 0


def _evaluate(args):
    from . import evaluate as EV
    seeds = range(args.start, args.start + args.seeds)
    rec = EV.evaluate_seeds(
        args.mode, args.deck, args.opp, seeds, args.library,
        params={}, workers=args.workers, profile=args.profile,
        family="cli")
    rec.pop("records", None)
    print(json.dumps(rec, ensure_ascii=False, indent=1))
    return 0


def main(argv=None):
    import argparse
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "play_hand":
        return _delegate("play_hand", argv[1:])
    p = argparse.ArgumentParser(prog="run_r21")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("audit_r20", "fairness", "zhanji_diag", "compare_policies",
                 "optimize_joint", "contribution", "singleton",
                 "interference", "acceptance", "generate_guide",
                 "cross_eval", "policy_stats", "performance"):
        sp = sub.add_parser(name)
        sp.add_argument("rest", nargs=argparse.REMAINDER)
    sp = sub.add_parser("evaluate")
    sp.add_argument("--mode", required=True)
    sp.add_argument("--deck", required=True)
    sp.add_argument("--opp", required=True)
    sp.add_argument("--library", required=True)
    sp.add_argument("--seeds", type=int, default=10)
    sp.add_argument("--start", type=int, default=14001)
    sp.add_argument("--workers", type=int, default=8)
    sp.add_argument("--profile", default=None)
    a = p.parse_args(argv)
    if a.cmd == "evaluate":
        return _evaluate(a)
    mod_map = {"fairness": "fairness", "zhanji_diag": "zhanji_diag",
               "compare_policies": "compare_policies",
               "optimize_joint": "joint_opt", "contribution": "contribution",
               "singleton": "singleton", "interference": "interference",
               "acceptance": "acceptance", "generate_guide": "guide",
               "cross_eval": "cross_eval", "audit_r20": "audit_r20",
               "policy_stats": "policy_stats", "performance": "performance"}
    return _delegate(mod_map[a.cmd], a.rest)


if __name__ == "__main__":
    raise SystemExit(main())
