"""CLI: compare two real decks (or run all built-in paired designs)."""
import argparse
import csv
import json
import os
import sys
import time

from . import deck_ops, paired, paired_eval
from .paired_summary import summarize_pair


def custom_pair(base, mod, opp, name="custom"):
    return {
        "name": name, "note": "custom deck comparison",
        "base_deck": base, "mod_deck": mod, "opp_deck": opp,
        "removed": [], "added": [],
        "diff": deck_ops.diff_cards(base, mod),
    }


def _resolve(path):
    if os.path.exists(path):
        return path
    return deck_ops.find_key(path)


def run_custom(base, mod, opp, seeds, opts, out_dir, resume=True):
    os.makedirs(out_dir, exist_ok=True)
    base, mod, opp = _resolve(base), _resolve(mod), _resolve(opp)
    pair = custom_pair(base, mod, opp)
    sample_path = os.path.join(out_dir, "custom_samples.json")
    saved = paired.load_json(sample_path, {"samples": []})
    done = {s["seed"]: s for s in saved.get("samples", [])}
    for seed in seeds:
        if resume and seed in done:
            continue
        t0 = time.perf_counter()
        s = paired_eval.evaluate_sample(pair, seed, opts)
        s["sample_elapsed_sec"] = round(time.perf_counter() - t0, 2)
        done[seed] = s
        saved["samples"] = [done[k] for k in sorted(done)]
        with open(sample_path, "w", encoding="utf-8") as fh:
            json.dump(saved, fh, ensure_ascii=False, indent=1, default=str)
    samples = [done[s] for s in sorted(done)]
    summary = summarize_pair(pair, samples)
    summary["diff"] = pair["diff"]
    summary["seeds"] = sorted(done)
    summary["options"] = opts
    with open(os.path.join(out_dir, "custom_summary.json"), "w",
              encoding="utf-8") as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=1, default=str)
    write_one_csv(summary, os.path.join(out_dir, "custom_summary.csv"))
    return summary


def write_one_csv(summary, path):
    d = summary["paired_win_rate_diff"]
    row = {
        "pair": summary["pair"], "samples": summary["samples"],
        "base_deck": summary["base_deck"], "mod_deck": summary["mod_deck"],
        "opp_deck": summary["opp_deck"],
        "base_wins": summary["base"]["wins"],
        "base_losses": summary["base"]["losses"],
        "base_continues": summary["base"]["continues"],
        "base_unknowns": summary["base"]["unknowns"],
        "mod_wins": summary["mod"]["wins"],
        "mod_losses": summary["mod"]["losses"],
        "mod_continues": summary["mod"]["continues"],
        "mod_unknowns": summary["mod"]["unknowns"],
        "delta_observed": d["observed_mod_minus_base"],
        "delta_lower": d["lower_bound"], "delta_upper": d["upper_bound"],
        "incomplete_pairs": d["incomplete_pairs"],
    }
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(row.keys()))
        w.writeheader()
        w.writerow(row)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-deck", default=None)
    ap.add_argument("--mod-deck", default=None)
    ap.add_argument("--opp-deck", default=None)
    ap.add_argument("--all-pairs", action="store_true")
    ap.add_argument("--only", default="")
    ap.add_argument("--samples", type=int, default=5)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--max-turns", type=int, default=4)
    ap.add_argument("--budget", type=int, default=3)
    ap.add_argument("--mode", default="v2", choices=["v2", "lua"])
    ap.add_argument("--turn-order", default="second",
                    choices=["first", "second"])
    ap.add_argument("--self-policy", default="greedy")
    ap.add_argument("--opponent-policy", default="greedy")
    ap.add_argument("--no-threat", action="store_true")
    ap.add_argument("--out", default="experiments/circular_v2/r16_results/"
                                     "compare_decks")
    ap.add_argument("--resume", action="store_true")
    args = ap.parse_args(argv)
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    if args.all_pairs:
        only = [x for x in args.only.split(",") if x] or None
        out = paired.run_all(
            args.out, tuple(range(args.seed, args.seed + args.samples)),
            {"max_turns": args.max_turns, "mode": args.mode,
             "check_threat": not args.no_threat,
             "self_player": 0 if args.turn_order == "first" else 1},
            only=only, resume=args.resume)
        print("ALL_PAIRS_DONE", out["elapsed_sec"])
        return 0
    if not (args.base_deck and args.mod_deck and args.opp_deck):
        raise SystemExit("need --base-deck --mod-deck --opp-deck or --all-pairs")
    seeds = list(range(args.seed, args.seed + args.samples))
    opts = {
        "max_turns": args.max_turns, "mode": args.mode,
        "lethal_budget": args.budget,
        "interference_budget": max(1, args.budget - 1),
        "threat_budget": max(1, args.budget - 1),
        "check_threat": not args.no_threat,
        "self_policy": args.self_policy,
        "opp_policy": args.opponent_policy,
        "self_player": 0 if args.turn_order == "first" else 1,
    }
    summary = run_custom(args.base_deck, args.mod_deck, args.opp_deck,
                         seeds, opts, args.out, resume=args.resume)
    d = summary["paired_win_rate_diff"]
    print(json.dumps({
        "pair": summary["pair"], "samples": summary["samples"],
        "diff": summary["diff"], "base": {
            "wins": summary["base"]["wins"],
            "losses": summary["base"]["losses"],
            "continues": summary["base"]["continues"],
            "unknowns": summary["base"]["unknowns"],
            "lethal_status_counts": summary["base"]["lethal_status_counts"],
            "guarantee_status_counts":
                summary["base"]["guarantee_status_counts"],
            "threat_status_counts": summary["base"]["threat_status_counts"]},
        "mod": {
            "wins": summary["mod"]["wins"],
            "losses": summary["mod"]["losses"],
            "continues": summary["mod"]["continues"],
            "unknowns": summary["mod"]["unknowns"],
            "lethal_status_counts": summary["mod"]["lethal_status_counts"],
            "guarantee_status_counts":
                summary["mod"]["guarantee_status_counts"],
            "threat_status_counts": summary["mod"]["threat_status_counts"]},
        "paired_win_rate_diff": d,
        "change_count": summary["change_count"],
        "out_dir": args.out,
    }, ensure_ascii=False, indent=1, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
