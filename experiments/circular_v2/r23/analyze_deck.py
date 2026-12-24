"""CLI: analyze a deck (registry name or arbitrary YDK path)."""
import argparse
import json
from pathlib import Path

from . import deck_analysis as DA
from . import decks as DK
from . import paths


def load_any(deck=None, ydk=None):
    if ydk:
        d = DK.parse_ydk(ydk)
        return Path(ydk).stem, d
    if not deck:
        raise SystemExit("需要 --deck 或 --ydk")
    return deck, DK.load_deck(deck)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="analyze_deck")
    ap.add_argument("--deck")
    ap.add_argument("--ydk")
    ap.add_argument("--depth", type=int, default=4)
    ap.add_argument("--budget", type=int, default=260)
    ap.add_argument("--choice-cap", type=int, default=4)
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--no-impact", action="store_true")
    ap.add_argument("--out")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    if args.ydk:
        name, d = load_any(ydk=args.ydk)
        paths.DECK_PATHS[name] = Path(args.ydk)
        paths.DECK_LABELS.setdefault(name, name)
    else:
        name = args.deck
    r = DA.analyze_deck(name, depth=args.depth, budget=args.budget,
                        choice_cap=args.choice_cap,
                        include_extra_impact=not args.no_impact,
                        save=True, jobs=args.jobs)
    if args.out:
        paths.write_json(args.out, r)
    if args.json:
        print(json.dumps({k: v for k, v in r.items() if k != "roles"},
                         ensure_ascii=False, indent=1, default=str))
    else:
        p = r["probability"]["exact"]
        print("%s：主 %d 额外 %d；任一动点 %.1f%%；动点+补点 %.1f%%" % (
            r["label"], r["main_count"], r["extra_count"],
            100 * p["present_prob"].get("starter_any", 0),
            100 * p["joint"].get("starter_and_extender", 0)))
        print(DA.render_deck_md(r))
    return r


if __name__ == "__main__":
    main()
