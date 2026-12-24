"""CLI entry point for R22 discovery, graph, planning and evaluation."""
import argparse
import json
import multiprocessing
import time
from pathlib import Path

from . import coldstart as CS
from . import decks_map as DM
from . import discover as DC
from . import graph as GR
from . import paths
from . import planner as PL
from . import plan_state as PS
from . import repair as RP
from . import executor as EX
from .trace import make_root


def cmd_discover(args):
    tag = args.deck
    deck, opp = DM.deck_paths(tag)
    seeds = DM.parse_seeds(args.seeds)
    t0 = time.perf_counter()
    db = DC.discover_seeds(
        deck, opp, seeds, mode=args.mode, node_budget=args.budget,
        time_limit=args.time, branch=args.branch, workers=args.workers,
        cfg_extra={"max_keep": args.max_keep})
    CS.write_manifest(deck, extra={
        "deck_tag": tag, "discovery_seeds": seeds,
        "config": db["meta"]["config"], "mode": "coldstart"})
    out = paths.OUT / "db"
    paths.ensure(out)
    dbp = out / f"{tag}.json"
    paths.write_json(dbp, db)
    gr = GR.build_resource_graph(db["tactics"], tag)
    paths.write_json(paths.OUT / f"graph_{tag}.json", {
        "stats": gr["stats"], "nodes": gr["nodes"],
        "edges": [{k: v for k, v in e.items() if k != "ops"}
                  for e in gr["edges"]]})
    summary = {
        "deck": tag, "seeds": seeds, "config": db["meta"]["config"],
        "stats": db["stats"],
        "wins": [s["seed"] for s in db["seeds"] if s.get("win")],
        "graph": gr["stats"], "isolation_violations":
        len(db["isolation"]["violations"]), "wall": round(
            time.perf_counter() - t0, 3),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0


def cmd_graph(args):
    db = json.loads((paths.OUT / "db" / f"{args.deck}.json")
                    .read_text(encoding="utf-8"))
    gr = GR.build_resource_graph(db["tactics"], args.deck)
    out = {"stats": gr["stats"], "nodes": gr["nodes"],
           "edges": [{k: v for k, v in e.items() if k != "ops"}
                     for e in gr["edges"]]}
    paths.write_json(paths.OUT / f"graph_{args.deck}.json", out)
    print(json.dumps(gr["stats"], ensure_ascii=False, indent=1))
    return 0


def cmd_plan(args):
    db = json.loads((paths.OUT / "db" / f"{args.deck}.json")
                    .read_text(encoding="utf-8"))
    deck, opp = DM.deck_paths(args.deck)
    goal = {"kind": "lethal", "opp_lp": args.opp_lp}
    res = RP.repair_plan(
        deck, opp, args.seed, db, goal=goal,
        max_attempts=args.attempts, return_route=args.route,
        planner_kwargs={"max_depth": args.depth, "max_nodes": args.nodes,
                        "time_limit": args.time})
    summary = {k: res.get(k) for k in
               ("ok", "win", "verified", "failure", "elapsed",
                "repair_success_attempt")}
    summary["attempts"] = len(res.get("attempts") or [])
    summary["steps"] = [s["tactic_id"] for s in res.get("steps") or []]
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    if args.out:
        op = Path(args.out)
        if not op.is_absolute():
            op = paths.ROOT / op
        paths.write_json(op, res)
    return 0


def cmd_eval(args):
    from . import evaluate as EV
    return EV.run_cli(args)


def cmd_visualize(args):
    from . import visualize as VZ
    tags = list(DM.DECKS) if args.deck == "all" else [args.deck]
    for tag in tags:
        print(VZ.generate(tag))
    return 0


def cmd_openings(args):
    from . import openings as OP
    tags = list(DM.DECKS) if args.deck == "all" else [args.deck]
    for tag in tags:
        r = OP.analyze(tag)
        print(tag, r["n_single_cards"], r["n_two_card_pairs"],
              r["n_chain_pairs"])
    return 0


def cmd_analyze(args):
    from . import code_audit as CA
    from . import deck_analysis as DA
    from . import equivalence as EQ
    tags = list(DM.DECKS) if args.deck == "all" else [args.deck]
    for tag in tags:
        e = EQ.analyze(tag)
        d = DA.analyze(tag)
        print(tag, "classes", e["n_equivalence_classes"],
              "overlap", len(d["overlap_cards"]))
    a = CA.run_audit()
    print("audit violations", a["n_violations"])
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="r22")
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("discover")
    d.add_argument("--deck", required=True, choices=list(DM.DECKS))
    d.add_argument("--seeds", default="15001-15020")
    d.add_argument("--mode", default="E2")
    d.add_argument("--budget", type=int, default=250)
    d.add_argument("--time", type=float, default=3.5)
    d.add_argument("--branch", type=int, default=4)
    d.add_argument("--workers", type=int, default=4)
    d.add_argument("--max-keep", type=int, default=2)
    d.set_defaults(func=cmd_discover)
    g = sub.add_parser("graph")
    g.add_argument("--deck", required=True, choices=list(DM.DECKS))
    g.set_defaults(func=cmd_graph)
    p = sub.add_parser("plan")
    p.add_argument("--deck", required=True, choices=list(DM.DECKS))
    p.add_argument("--seed", required=True, type=int)
    p.add_argument("--opp-lp", type=int, default=8000)
    p.add_argument("--attempts", type=int, default=12)
    p.add_argument("--depth", type=int, default=10)
    p.add_argument("--nodes", type=int, default=2500)
    p.add_argument("--time", type=float, default=2.0)
    p.add_argument("--route", action="store_true")
    p.add_argument("--out")
    p.set_defaults(func=cmd_plan)
    e = sub.add_parser("eval")
    e.add_argument("--deck", default="all")
    e.add_argument("--seeds", default="14201-14300")
    e.add_argument("--methods", default="h1,hyper,repair")
    e.add_argument("--out")
    e.add_argument("--workers", type=int, default=4)
    e.add_argument("--hyper-time", type=float, default=0.8)
    e.add_argument("--hyper-nodes", type=int, default=800)
    e.add_argument("--repair-attempts", type=int, default=5)
    e.set_defaults(func=cmd_eval)
    v = sub.add_parser("visualize")
    v.add_argument("--deck", default="all",
                   choices=["all"] + list(DM.DECKS))
    v.set_defaults(func=cmd_visualize)
    op = sub.add_parser("openings")
    op.add_argument("--deck", default="all",
                    choices=["all"] + list(DM.DECKS))
    op.set_defaults(func=cmd_openings)
    an = sub.add_parser("analyze")
    an.add_argument("--deck", default="all",
                    choices=["all"] + list(DM.DECKS))
    an.set_defaults(func=cmd_analyze)
    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    multiprocessing.freeze_support()
    raise SystemExit(main())
