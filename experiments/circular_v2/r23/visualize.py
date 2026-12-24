"""Build the static Chinese player-facing HTML tool from R23 results."""
import json
import argparse
from pathlib import Path

from . import deck_analysis as DA
from . import identity as ID
from . import paths
from . import visual_template as TPL


def _slim_deck(r):
    edges = list((r.get("compat", {}).get("matrix", {}).get("edges") or {}).values())
    ex_struct = r.get("extra_structure") or {}
    return {
        "name": r.get("deck"), "label": r.get("label"),
        "main_count": r.get("main_count"), "extra_count": r.get("extra_count"),
        "cards": r.get("cards") or [],
        "edges": edges,
        "hyperedges": r.get("compat", {}).get("hyperedges") or [],
        "conflicts": r.get("compat", {}).get("conflicts") or [],
        "extra_structure": ex_struct,
        "extra_impact": r.get("extra_impact"),
        "probability": r.get("probability", {}).get("exact") or {},
        "probability_sample_diff": (r.get("probability", {})
                                    .get("exact_vs_sample") or {}),
    }


def _card_db(slim_decks):
    db = {}
    for d in slim_decks.values():
        for c in d["cards"]:
            cid = str(c["card"])
            if cid not in db:
                db[cid] = {"card": c["card"], "name": c["name"],
                           "identity": c.get("identity")}
    return db


def _acceptance():
    p = paths.OUT / "acceptance" / "acceptance_report.json"
    if not p.exists():
        return {}
    d = paths.read_json(p, {})
    return {
        "user": {"summary": d.get("user", {}).get("summary"),
                 "rows": [{k: r.get(k) for k in (
                     "case", "card", "name", "deck", "expected_present",
                     "expected_absent", "predicted_roles", "matched",
                     "missing_expected", "unexpected_roles", "semantic_status")}
                     for r in d.get("user", {}).get("rows") or []]},
        "heldout": {"summary": d.get("heldout", {}).get("summary"),
                    "rows": [{k: r.get(k) for k in (
                        "card", "name", "deck", "expected_present",
                        "expected_absent", "predicted_roles", "matched",
                        "missing_expected", "unexpected_roles",
                        "semantic_status")}
                        for r in d.get("heldout", {}).get("rows") or []]},
    }


def build_html(decks=("zhanji", "yaosheng", "hero"), out=None):
    slim = {}
    for name in decks:
        jp = paths.OUT / ("deck_%s.json" % name)
        r = paths.read_json(jp)
        if r is None:
            r = DA.analyze_deck(name, depth=4, budget=260, choice_cap=4,
                                save=True)
        slim[name] = _slim_deck(r)
    payload = {
        "decks": slim,
        "deck_order": [n for n in decks if n in slim],
        "card_db": _card_db(slim),
        "acceptance": _acceptance(),
    }
    html = TPL.HTML.replace("__R23_DATA__",
                            json.dumps(payload, ensure_ascii=False,
                                       separators=(",", ":")))
    out = out or (paths.OUT / "visual.html")
    paths.write_text(out, html)
    paths.write_text(paths.OUT / "index.html", html)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(prog="visualize")
    ap.add_argument("--decks", nargs="*", default=["zhanji", "yaosheng", "hero"])
    ap.add_argument("--out")
    args = ap.parse_args(argv)
    print(str(build_html(decks=args.decks, out=args.out)))


if __name__ == "__main__":
    main()
