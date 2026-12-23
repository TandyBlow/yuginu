"""R11 P0: paired real-engine cross contrast (main x extra)."""
import json
import time
from collections import Counter
from pathlib import Path

from ..r10 import loader, routes as R, semantics_r10, verify_summary as VS
from ..r8 import core
from ..r8.semantics import SemanticSource
from ..r9 import specs
from . import common
from .cross_engine_parts import (CONFIG, _deltas, _eval_opening, _paired,
                                 _replay, _summarize)

def _run_seeds(seeds, deck_keys, out_dir, world, src, label):
    decks = common.deck_sets()
    facts_cache, tactics, recs = {}, {}, []
    for r in world["routes"]:
        tid = r.get("tactic_id")
        tactics[tid] = r.get("tactic")
        for t in r.get("tactic_ids") or ():
            tactics.setdefault(t, r.get("tactic"))
    for tid, rec in world["tactics"].items():
        tactics.setdefault(tid, rec["tactic"])
    progress = out_dir / f"progress_{label}.jsonl"
    done = set()
    if progress.exists():
        for line in progress.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rec = json.loads(line)
                done.add((rec["deck"], rec["seed"]))
                recs.append(rec)
    t0 = time.perf_counter()
    for name in deck_keys:
        d = decks[name]
        rb = {"full": R.routes_for_goal(
            world["routes"], world["goals"]["full"], extra_codes=d["extra"])}
        for seed in seeds:
            if (name, seed) in done:
                continue
            sp = specs.opening_from_counts(d["main"], d["extra"], seed)
            key = tuple(sorted(core.semantic_scope(sp)))
            if key not in facts_cache:
                facts_cache[key] = src.load_all(list(key))
            rec = _eval_opening(sp, world["goals"], rb, tactics, src,
                                facts_cache[key], world["goals"]["full"])
            rec.update({"deck": name, "seed": int(seed)})
            recs.append(rec)
            with progress.open("a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False, default=str) + "\n")
    summary = _summarize(recs, deck_keys)
    paired = {}
    by = {(r["deck"], r["seed"]): r for r in recs}
    for a, b in (("C", "A"), ("D", "B"), ("B", "A"), ("D", "C"),
                 ("D", "A"), ("E", "A")):
        if a in deck_keys and b in deck_keys:
            ra = [by[(a, s)] for s in seeds if (a, s) in by]
            rb2 = [by[(b, s)] for s in seeds if (b, s) in by]
            paired[f"{a}_minus_{b}"] = {
                "engine": _paired(ra, rb2, "verified"),
                "math": _paired(ra, rb2, "math")}
    return {"schema": "r11_cross_engine_v1", "label": label,
            "config": CONFIG, "seeds": [int(s) for s in seeds],
            "decks": list(deck_keys), "summary": summary,
            "deltas": _deltas(summary, label), "paired": paired,
            "elapsed_sec": round(time.perf_counter() - t0, 3),
            "records": recs}


def run(seeds=None, label="r10_150", deck_keys=("A", "B", "C", "D", "E")):
    out_dir = common.ensure("cross")
    world = loader.load_world(apply_semantics=True, include_r10=True)
    semantics_r10.apply()
    src = SemanticSource("raw_lua_only")
    seeds = list(seeds if seeds is not None else common.R10_SEEDS)
    res = _run_seeds(seeds, deck_keys, out_dir, world, src, label)
    src.close()
    common.write_json(out_dir / f"engine_{label}.json", res)
    rows = []
    for name, s in res["summary"].items():
        row = {"deck": name, **{k: v for k, v in s.items()
                                if not isinstance(v, (dict, list))}}
        for g, v in s["per_goal_engine_rate"].items():
            row[f"goal_{g}"] = v
        rows.append(row)
    common.write_csv(out_dir / f"engine_{label}.csv", rows)
    print(json.dumps({"label": label, "elapsed": res["elapsed_sec"],
                      "full": {n: s["engine_verified_rate"]
                               for n, s in res["summary"].items()},
                      "deltas": res["deltas"].get("engine_verified_rate")},
                     ensure_ascii=False))
    return res


def refresh(path):
    """Recompute summary/deltas from saved records without engine calls."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    recs = data["records"]
    summary = _summarize(recs, data["decks"])
    by = {(r["deck"], r["seed"]): r for r in recs}
    seeds = data["seeds"]
    paired = {}
    for a, b in (("C", "A"), ("D", "B"), ("B", "A"), ("D", "C"),
                 ("D", "A"), ("E", "A")):
        if a in data["decks"] and b in data["decks"]:
            ra = [by[(a, s)] for s in seeds if (a, s) in by]
            rb = [by[(b, s)] for s in seeds if (b, s) in by]
            paired[f"{a}_minus_{b}"] = {
                "engine": _paired(ra, rb, "verified"),
                "math": _paired(ra, rb, "math")}
    data["summary"] = summary
    data["deltas"] = _deltas(summary, data["label"])
    data["paired"] = paired
    common.write_json(path, data)
    return data


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", default="r10_150")
    ap.add_argument("--seeds", default="r10")
    ap.add_argument("--decks", default="ABCDE")
    args = ap.parse_args()
    if args.seeds == "holdout":
        seeds = common.R11_HOLDOUT_SEEDS
    else:
        seeds = common.R10_SEEDS
    run(seeds=seeds, label=args.label, deck_keys=tuple(args.decks))
