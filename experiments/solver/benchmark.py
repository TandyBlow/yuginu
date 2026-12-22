"""Generic .ydk benchmark entry point (no card-specific search logic)."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from experiments.circular_v2.native_duel import find_root
from experiments.circular_v2.r4.config import SearchConfig
from experiments.circular_v2.r4.search import run_search
from experiments.circular_v2.r4.ydk import (
    build_scenario, load_ydk, validate_deck)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--deck", required=True)
    ap.add_argument("--opponent")
    ap.add_argument("--script-source", default="lua")
    ap.add_argument("--algorithm", default="dfs")
    ap.add_argument("--pruning-mode", default="optimized")
    ap.add_argument("--action-order", default="default")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--time-budget", type=float, default=30.0)
    ap.add_argument("--node-budget", type=int, default=1500)
    ap.add_argument("--turn-limit", type=int, default=2)
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--first-player", type=int, default=0, choices=(0, 1))
    ap.add_argument("--hand", help="comma-separated card ids")
    ap.add_argument("--hand-size", type=int, default=5)
    ap.add_argument("--no-shuffle", action="store_true")
    ap.add_argument("--validate-only", action="store_true")
    ap.add_argument("--out", type=Path)
    args = ap.parse_args(argv)
    deck = load_ydk(args.deck)
    opponent = load_ydk(args.opponent) if args.opponent else None
    report = validate_deck(deck, root=ROOT)
    if opponent:
        report["opponent"] = validate_deck(opponent, root=ROOT)
    if args.validate_only or not report["valid"]:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0 if report["valid"] else 2
    hand = [int(x) for x in args.hand.split(",") if x.strip()] if args.hand else None
    spec = build_scenario(deck, opponent=opponent, hand=hand,
                          hand_size=args.hand_size, seed=args.seed,
                          first_player=args.first_player,
                          shuffle_deck=not args.no_shuffle, name=Path(args.deck).stem)
    spec["turn_limit"] = args.turn_limit
    cfg = SearchConfig(script_source=args.script_source,
                       search_algorithm=args.algorithm,
                       pruning_mode=args.pruning_mode,
                       action_order=args.action_order,
                       node_budget=args.node_budget,
                       time_budget=args.time_budget,
                       turn_limit=args.turn_limit, workers=args.workers,
                       seed=args.seed)
    res = run_search(spec, cfg, root=find_root())
    out = {"deck": str(args.deck), "opponent": args.opponent,
           "validation": report, "initial_hand": spec["hand"],
           "summary": res["summary"]}
    text = json.dumps(out, ensure_ascii=False, indent=2)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
