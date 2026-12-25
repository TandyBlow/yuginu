"""R24 CLI: analyze hands, random draw, replace/disable diffs, run pipeline."""
import argparse
import json
import sys

from experiments.circular_v2.r231 import decks as DK

from . import paths
from . import visual_r24_ops as OP


def _deck(args):
    if args.ydk:
        return OP.parse_text(open(args.ydk, encoding="utf-8-sig").read())
    return DK.load_deck(args.deck)


def _hand(args, deck):
    if args.hand:
        return [int(x) for x in args.hand.replace(",", " ").split()]
    return OP.random_hand(deck, args.seed)["hand"]


def cmd_analyze(args):
    deck = _deck(args)
    hand = _hand(args, deck)
    r = OP.analyze(deck, hand, opp_window=args.opp_window)
    print(r["zh"])
    if args.json:
        paths.write_json(args.json, r)
    return r


def cmd_conflicts(args):
    deck = _deck(args)
    r = OP.analyze(deck, _hand(args, deck), opp_window=args.opp_window)
    for c in r["conflicts"]:
        print(c["type"], "|", c["contested_resource"],
              "| reorder=", c["avoidable_by_reorder"],
              "| genuine=", c["genuine_incompatibility"])
    return r


def cmd_replace(args):
    deck = _deck(args)
    r = OP.replace_card(deck, _hand(args, deck), args.index, args.new_cid)
    print(r["zh"])
    if r.get("analysis"):
        print(r["analysis"]["zh"])
    return r


def cmd_disable(args):
    deck = _deck(args)
    r = OP.disable_effect(deck, _hand(args, deck), args.cid, args.eid)
    print(r["zh"])
    return r


def cmd_serve(args):
    from . import visual_r24 as V
    V.serve(args.port)


def cmd_run_all(args):
    from . import run_r24
    d = run_r24.run_all(skip=set(args.skip or ()))
    print(json.dumps(d, ensure_ascii=False, default=str)[:1500])
    return d


def main(argv=None):
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--deck", default="zhanji")
    common.add_argument("--ydk")
    common.add_argument("--hand", help="comma/space cids; omit for random")
    common.add_argument("--seed", type=int, default=7)
    common.add_argument("--opp-window", action="store_true")
    common.add_argument("--json")
    ap = argparse.ArgumentParser(prog="r24")
    sub = ap.add_subparsers(dest="cmd")
    for name in ("analyze", "conflicts"):
        sub.add_parser(name, parents=[common])
    p = sub.add_parser("replace", parents=[common])
    p.add_argument("--index", type=int, required=True)
    p.add_argument("--new-cid", type=int, required=True)
    p = sub.add_parser("disable", parents=[common])
    p.add_argument("--cid", type=int, required=True)
    p.add_argument("--eid", required=True)
    p = sub.add_parser("serve")
    p.add_argument("--port", type=int, default=8766)
    p = sub.add_parser("run-all")
    p.add_argument("--skip", nargs="*")
    args = ap.parse_args(argv)
    for k, v in (("deck", "zhanji"), ("seed", 7), ("opp_window", False),
                 ("ydk", None), ("hand", None), ("json", None)):
        if not hasattr(args, k):
            setattr(args, k, v)
    fn = {"analyze": cmd_analyze, "conflicts": cmd_conflicts,
          "replace": cmd_replace, "disable": cmd_disable,
          "serve": cmd_serve, "run-all": cmd_run_all}.get(
              args.cmd or "analyze", cmd_analyze)
    return fn(args)


if __name__ == "__main__":
    main(sys.argv[1:])
