"""CLI: run a generic extra-deck target sweep with resume/caching."""
import argparse
import json
import sys
import time

from . import core
from .runner import run_sweep
from .targets import enumerate_targets, extra_counter

DECKS = {"elf_candidate": core.ELF_CAND, "elf_original": core.ELF_ORIG,
         "math_candidate": core.MATH_CAND, "math_original": core.MATH_ORIG,
         "nine": "nine"}


def _spec_for(args):
    deck = DECKS.get(args.deck, args.deck)
    if deck == "nine":
        return core.nine_spec(int(args.starter or 36521307), seed=args.seed)
    if args.starter:
        extra = [int(x) for x in args.extra_hand.split(",") if x] \
            if args.extra_hand else []
        return core.starter_spec(deck, int(args.starter), seed=args.seed,
                                 extra_hand=extra)
    return core.natural_spec(deck, args.seed)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--deck", default="elf_candidate")
    ap.add_argument("--starter", type=int, default=None)
    ap.add_argument("--extra-hand", default="")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--sizes", default="1,2,3")
    ap.add_argument("--out", required=True)
    ap.add_argument("--mode", default="hybrid")
    ap.add_argument("--algorithm", default="greedy")
    ap.add_argument("--heuristic", default="goal_count")
    ap.add_argument("--max-expansions", type=int, default=1000)
    ap.add_argument("--time-limit", type=float, default=10.0)
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--repair", action="store_true")
    ap.add_argument("--max-repairs", type=int, default=2)
    ap.add_argument("--script-source", default="lua")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args(argv)
    spec = _spec_for(args)
    sizes = tuple(int(x) for x in args.sizes.split(",") if x)
    t_gen = time.perf_counter()
    targets = enumerate_targets(extra_counter(spec), sizes=sizes)
    gen_sec = time.perf_counter() - t_gen
    if args.limit:
        targets = targets[:args.limit]
    cfg = {
        "algorithm": args.algorithm, "heuristic": args.heuristic,
        "max_expansions": args.max_expansions,
        "time_limit": args.time_limit, "repair": bool(args.repair),
        "max_repairs": args.max_repairs,
        "script_source": args.script_source, "seed": args.seed,
    }
    t0 = time.perf_counter()
    res = run_sweep(spec, targets, args.out, cfg, mode=args.mode,
                    workers=args.workers, force=args.force)
    total_sec = time.perf_counter() - t0
    summary = dict(res["summary"])
    summary["generation_sec"] = round(gen_sec, 6)
    summary["total_cli_sec"] = round(total_sec, 4)
    summary["deck"] = args.deck
    summary["starter"] = args.starter
    out_dir = res["out_dir"]
    with open(f"{out_dir}/summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=1, sort_keys=True)
    print(json.dumps(summary, ensure_ascii=False, indent=1)[:3000])
    return 0


if __name__ == "__main__":
    sys.exit(main())
