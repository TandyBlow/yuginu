"""CLI: explain a generated deck file (.ydk) in Chinese."""
import argparse
import json
from collections import Counter
from pathlib import Path

from . import build_core as BC, paths as P


def explain(deck_path, pool=None, seed=259):
    deck_path = Path(deck_path)
    yd = P.read_ydk(deck_path)
    base = deck_path.with_suffix("")
    md = base.with_suffix(".md")
    doc = None
    for cand in (base.with_suffix(".json"),):
        if cand.exists():
            try:
                doc = json.loads(cand.read_text(encoding="utf-8"))
            except Exception:
                doc = None
    mc = Counter(int(c) for c in yd["main"])
    xc = Counter(int(c) for c in yd["extra"])
    from experiments.circular_v2.r255 import deckbuild as DB
    legal = DB.validate_counts(yd["main"], yd["extra"], main_size=40)
    out = {"deck": str(deck_path), "main_size": len(yd["main"]),
           "extra_size": len(yd["extra"]),
           "legal": legal["ok"], "legal_errors": legal["errors"],
           "main_counts": {str(k): v for k, v in sorted(mc.items())},
           "extra_counts": {str(k): v for k, v in sorted(xc.items())},
           "main_names": [P.card_name(c) for c in sorted(mc.elements())],
           "extra_names": [P.card_name(c) for c in sorted(xc.elements())]}
    if doc:
        out["metrics"] = doc.get("metrics")
        out["core_tactics"] = doc.get("core_tactics_summary")
        out["hand_classes"] = doc.get("hand_classes")
        out["tactic_verification"] = doc.get("tactic_verification")
        out["pair_verification"] = doc.get("pair_verification")
    text = md.read_text(encoding="utf-8") if md.exists() else None
    out["report_text"] = text
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="R25.9 explain a deck")
    ap.add_argument("--deck", required=True)
    ap.add_argument("--pool", default=None)
    ap.add_argument("--seed", type=int, default=259)
    args = ap.parse_args(argv)
    P.utf8_stdio()
    res = explain(args.deck, pool=args.pool, seed=args.seed)
    if res.get("report_text"):
        print(res["report_text"])
    else:
        print("主卡组 (%d):" % res["main_size"])
        for cid, n in res["main_counts"].items():
            print("%dx %s (%s)" % (n, P.card_name(int(cid)), cid))
        print("额外卡组 (%d):" % res["extra_size"])
        for cid, n in res["extra_counts"].items():
            print("%dx %s (%s)" % (n, P.card_name(int(cid)), cid))
    print(json.dumps({"legal": res["legal"],
                      "main_size": res["main_size"],
                      "extra_size": res["extra_size"]},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
