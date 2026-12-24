"""R18 engineering CLI: find_lethal, benchmark, extract_tactics, reports."""
import argparse
import json
import time

from ..r16 import decks
from ..r16.turns import prefix_to_turn
from ..r17.backend import shared_corpus_instance
from . import ablations, cegar, failure_audit, paths, reports
from . import routes_text
from . import tactics, testset, verify_states
from . import v2_features as VF
from .search_runner import run_search


def cmd_find_lethal(args):
    corpus = shared_corpus_instance()
    self_deck, opp_deck = paths.GROUPS[args.group]
    spec, meta = decks.build_initial_state(self_deck, opp_deck,
                                           seed=args.seed, self_player=1)
    adv = prefix_to_turn(spec, player=1, corpus=corpus)
    rec = run_search(spec, prefix=adv["prefix"], player=1, algo=args.algo,
                     budget=args.budget,
                     information_mode=args.info_mode,
                     use_v2=not args.no_v2, ordering=args.ordering,
                     beam_width=args.beam_width, macro_level=args.macro,
                     time_limit=args.time_limit, verify=True, corpus=corpus)
    rec["group"] = args.group
    rec["seed"] = args.seed
    rec["opening_hand"] = [
        {"code": c, "name": VF.card_label(c)}
        for c in meta["expected_self_opening"]]
    out_dir = paths.ensure(paths.OUT / "find_lethal")
    stem = f"{args.group}_seed{args.seed}_{args.algo}"
    jp = out_dir / f"{stem}.json"
    paths.write_json(jp, rec)
    route_md = routes_text.write_route_text(
        rec.get("route") or [], f"{stem}.md",
        header=f"# {args.group} seed {args.seed} {args.algo}\n"
               f"status={rec.get('status')} route_len="
               f"{len(rec.get('route') or [])}\n"
               f"replay={rec.get('independent_replay')}\n")
    print(json.dumps({
        "status": rec.get("status"), "found": rec.get("found"),
        "route_len": len(rec.get("route") or []),
        "replay": rec.get("independent_replay"),
        "json": paths.rel(jp), "route_md": paths.rel(route_md),
        "opening_hand": rec["opening_hand"],
    }, ensure_ascii=False, indent=1))
    if rec.get("route"):
        print(routes_text.route_to_chinese(rec["route"][:15]))
    return 0


def cmd_benchmark(args):
    t0 = time.perf_counter()
    suites = args.suite
    if "all" in suites or "algo" in suites:
        out = ablations.run_algorithm_benchmark(
            budget=args.budget, time_limit=args.time_limit)
        print("algo", {k: v["summary"] for k, v in out["results"].items()})
    if "all" in suites or "beam" in suites:
        out = ablations.run_beam_widths(
            budget=args.budget, time_limit=args.time_limit)
        print("beam", {k: v["summary"] for k, v in out["results"].items()})
    if "all" in suites or "ablation" in suites:
        out = ablations.run_ablations(
            budget=args.budget, time_limit=args.time_limit)
        print("ablation", {k: v["summary"] for k, v in out["results"].items()})
    if "all" in suites or "fairness" in suites:
        out = ablations.run_info_fairness(
            budget=args.budget, time_limit=args.time_limit)
        print("fairness", {k: v["summary"] for k, v in out["results"].items()})
    print("benchmark_sec", round(time.perf_counter() - t0, 2))
    return 0


def cmd_extract_tactics(args):
    out = tactics.run_tactic_discovery(horizon=args.horizon)
    print(json.dumps({k: len(v.get("tactics", []))
                      for k, v in out.get("cases", {}).items()},
                     ensure_ascii=False))
    print(reports.build_reports())
    return 0


def cmd_verify_backend(args):
    out = verify_states.run_verify_states(
        min_states=args.min_states, min_checks=args.min_checks,
        max_seconds=args.max_seconds)
    paths.write_json(paths.OUT / "verify_states.json", out)
    print({k: out[k] for k in ("ok", "distinct_states",
                               "continuation_checks", "elapsed_sec")})
    return 0


def cmd_audit_failure(args):
    out = failure_audit.run_audit(budget=args.budget,
                                  time_limit=args.time_limit)
    print({k: v["status"] for k, v in out["records"].items()},
          out["report"])
    return 0


def cmd_make_testset(args):
    out = testset.build_testset(budget=args.budget,
                                time_limit=args.time_limit)
    print(out)
    return 0


def cmd_cegar(args):
    print(cegar.demo_cegar(group=args.group, seed=args.seed))
    return 0


def cmd_report(args):
    print(reports.build_reports())
    return 0


def build_parser():
    p = argparse.ArgumentParser(prog="python -m experiments.circular_v2.r18.run_r18")
    sub = p.add_subparsers(dest="cmd", required=True)
    fl = sub.add_parser("find_lethal")
    fl.add_argument("--group", default="A_zhanji_vs_yaosheng",
                    choices=sorted(paths.GROUPS))
    fl.add_argument("--seed", type=int, default=7)
    fl.add_argument("--algo", default="H1")
    fl.add_argument("--budget", type=int, default=120)
    fl.add_argument("--beam-width", type=int, default=8)
    fl.add_argument("--info-mode", default="public_info")
    fl.add_argument("--ordering", default="v2")
    fl.add_argument("--macro", default="prompt_level")
    fl.add_argument("--time-limit", type=float, default=20.0)
    fl.add_argument("--no-v2", action="store_true")
    fl.set_defaults(func=cmd_find_lethal)
    bm = sub.add_parser("benchmark")
    bm.add_argument("--suite", nargs="+", default=["all"],
                    choices=["all", "algo", "beam", "ablation", "fairness"])
    bm.add_argument("--budget", type=int, default=80)
    bm.add_argument("--time-limit", type=float, default=5.0)
    bm.set_defaults(func=cmd_benchmark)
    et = sub.add_parser("extract_tactics")
    et.add_argument("--horizon", type=int, default=12)
    et.set_defaults(func=cmd_extract_tactics)
    vb = sub.add_parser("verify_backend")
    vb.add_argument("--min-states", type=int, default=1000)
    vb.add_argument("--min-checks", type=int, default=10000)
    vb.add_argument("--max-seconds", type=float, default=240.0)
    vb.set_defaults(func=cmd_verify_backend)
    af = sub.add_parser("audit_failure")
    af.add_argument("--budget", type=int, default=1500)
    af.add_argument("--time-limit", type=float, default=25.0)
    af.set_defaults(func=cmd_audit_failure)
    mt = sub.add_parser("make_testset")
    mt.add_argument("--budget", type=int, default=120)
    mt.add_argument("--time-limit", type=float, default=20.0)
    mt.set_defaults(func=cmd_make_testset)
    cg = sub.add_parser("cegar")
    cg.add_argument("--group", default="A_zhanji_vs_yaosheng")
    cg.add_argument("--seed", type=int, default=1)
    cg.set_defaults(func=cmd_cegar)
    rp = sub.add_parser("report")
    rp.set_defaults(func=cmd_report)
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    return args.func(args) or 0


if __name__ == "__main__":
    raise SystemExit(main())
