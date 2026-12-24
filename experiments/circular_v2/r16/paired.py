"""Paired deck replacement experiment runner with resume and CSV export."""
import csv
import json
import os
import time

from . import deck_ops, paired_eval
from .paired_summary import summarize_pair

DEFAULT_OPTS = {
    "max_turns": 4, "max_prompts": 500, "lethal_budget": 3,
    "interference_budget": 2, "threat_budget": 2, "check_threat": True,
    "mode": "v2",
}


def load_json(path, default):
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    return default


def run_pair(pair, seeds, opts, out_dir, resume=True):
    pair_dir = os.path.join(out_dir, "samples")
    os.makedirs(pair_dir, exist_ok=True)
    path = os.path.join(pair_dir, f"{pair['name']}.json")
    saved = load_json(path, {"pair": pair["name"], "samples": []})
    done = {s["seed"]: s for s in saved.get("samples", [])}
    for seed in seeds:
        if resume and seed in done:
            continue
        t0 = time.perf_counter()
        sample = paired_eval.evaluate_sample(pair, seed, opts)
        sample["sample_elapsed_sec"] = round(time.perf_counter() - t0, 2)
        done[seed] = sample
        saved["samples"] = [done[s] for s in sorted(done)]
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(saved, fh, ensure_ascii=False, indent=1, default=str)
    samples = [done[s] for s in sorted(done)]
    summary = summarize_pair(pair, samples)
    summary["seeds"] = sorted(done)
    summary["options"] = opts
    return summary, samples


def write_csv(pairs_summary, path):
    rows = []
    for s in pairs_summary:
        row = {
            "pair": s["pair"], "samples": s["samples"], "note": s["note"],
            "base_wins": s["base"]["wins"],
            "base_losses": s["base"]["losses"],
            "base_draws": s["base"]["draws"],
            "base_continues": s["base"]["continues"],
            "base_unknowns": s["base"]["unknowns"],
            "mod_wins": s["mod"]["wins"], "mod_losses": s["mod"]["losses"],
            "mod_draws": s["mod"]["draws"],
            "mod_continues": s["mod"]["continues"],
            "mod_unknowns": s["mod"]["unknowns"],
            "delta_observed": s["paired_win_rate_diff"]["observed_mod_minus_base"],
            "delta_lower": s["paired_win_rate_diff"]["lower_bound"],
            "delta_upper": s["paired_win_rate_diff"]["upper_bound"],
            "incomplete_pairs": s["paired_win_rate_diff"]["incomplete_pairs"],
            "change_count": s["change_count"],
        }
        rows.append(row)
    if not rows:
        return
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def run_all(out_dir="experiments/circular_v2/r16_results/paired",
            seeds=tuple(range(1, 6)), opts=None, only=None, resume=True,
            verbose=True):
    t0 = time.perf_counter()
    opts = dict(DEFAULT_OPTS, **(opts or {}))
    os.makedirs(out_dir, exist_ok=True)
    pair_root = os.path.join(out_dir, "paired_decks")
    pairs = deck_ops.pair_designs(pair_root)
    if only:
        wanted = set(only)
        pairs = [p for p in pairs if p["name"] in wanted]
    summaries = []
    for p in pairs:
        t_pair = time.perf_counter()
        summary, _samples = run_pair(p, list(seeds), opts, out_dir,
                                     resume=resume)
        summary["pair_elapsed_sec"] = round(time.perf_counter() - t_pair, 2)
        summaries.append(summary)
        if verbose:
            d = summary["paired_win_rate_diff"]
            print(f"{p['name']}: n={summary['samples']} "
                  f"base W/L/C/U={summary['base']['wins']}/"
                  f"{summary['base']['losses']}/{summary['base']['continues']}/"
                  f"{summary['base']['unknowns']} "
                  f"mod={summary['mod']['wins']}/"
                  f"{summary['mod']['losses']}/{summary['mod']['continues']}/"
                  f"{summary['mod']['unknowns']} diff={d['observed_mod_minus_base']} "
                  f"[{d['lower_bound']},{d['upper_bound']}] "
                  f"pair_sec={summary['pair_elapsed_sec']}", flush=True)
        partial = {
            "schema": "r16_paired_v1", "config": {
                "seeds": list(seeds), "options": opts,
                "resume": resume},
            "pairs": summaries,
        }
        with open(os.path.join(out_dir, "paired_summary.json"), "w",
                  encoding="utf-8") as fh:
            json.dump(partial, fh, ensure_ascii=False, indent=1, default=str)
        write_csv(summaries, os.path.join(out_dir, "paired_summary.csv"))
    out = {
        "schema": "r16_paired_v1",
        "config": {"seeds": list(seeds), "options": opts},
        "pairs": summaries,
        "elapsed_sec": round(time.perf_counter() - t0, 2),
        "notes": [
            "paired seeds use the same shuffle seed for base and replacement "
            "deck and the same opponent deck",
            "current lethal checks advance opponent turn 1 by a decline "
            "policy; this is a forced-prefix state, not a full real game",
            "all unresolved statuses are kept in the denominator and bounds",
        ],
    }
    with open(os.path.join(out_dir, "paired_summary.json"), "w",
              encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1, default=str)
    write_csv(summaries, os.path.join(out_dir, "paired_summary.csv"))
    return out


if __name__ == "__main__":
    import argparse
    import sys
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--samples", type=int, default=5)
    ap.add_argument("--start", type=int, default=1)
    ap.add_argument("--out", default="experiments/circular_v2/r16_results/paired")
    ap.add_argument("--only", default="")
    ap.add_argument("--no-threat", action="store_true")
    ap.add_argument("--max-turns", type=int, default=4)
    args = ap.parse_args()
    seeds = tuple(range(args.start, args.start + args.samples))
    only = [x for x in args.only.split(",") if x] or None
    opts = {"max_turns": args.max_turns, "check_threat": not args.no_threat}
    out = run_all(args.out, seeds, opts, only=only, resume=True)
    print("TOTAL_SEC", out["elapsed_sec"])
