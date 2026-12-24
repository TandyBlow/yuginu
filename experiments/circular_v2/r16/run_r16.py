"""R16 CLI: run suite sections or arbitrary real-deck duel batches."""
import argparse
import concurrent.futures as cf
import csv
import json
import os
import sys
import time

from . import decks, deck_ops
from .battle_runner import run_directed
from .format import route_zh
from .lethal import find_lethal
from .policy import resolve_policy
from .suite import DEFAULT_OUT, run_suite
from .turns import prefix_to_turn


def parse_seeds(text):
    out = []
    for part in text.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            out.extend(range(int(a), int(b) + 1))
        else:
            out.append(int(part))
    return out


def _duel_one(payload):
    self_deck, opp_deck, seed, self_player, opts = payload
    t0 = time.perf_counter()
    spec, meta = decks.build_initial_state(
        self_deck, opp_deck, seed=seed, self_player=self_player)
    r = run_directed(
        spec, resolve_policy(opts["self_policy"]),
        opp_policy=(resolve_policy(opts["opp_policy"])
                    if opts.get("opp_policy") else None),
        name=f"duel_seed{seed}", max_turns=opts["max_turns"],
        max_prompts=opts["max_prompts"], mode=opts["mode"],
        strict_scripts=opts.get("strict_scripts", False))
    rec = {
        "seed": seed, "self_player": self_player, "meta": meta,
        "status": r["status"], "win_event": r["win_event"],
        "replay_consistency": r["replay_consistency"],
        "fallback_scripts": r["fallback_scripts"],
        "raw_message_types": r["raw_message_types"],
        "raw_batch_count": r["raw_batch_count"],
        "events": r["events"], "actions": r["actions"],
        "prompts": r["prompts"], "final_summary": r["final_summary"],
        "final_digest": r["final_digest"],
        "route_zh": route_zh(r["actions"], self_player),
        "elapsed_sec": round(time.perf_counter() - t0, 3),
    }
    if opts.get("lethal_budget"):
        adv = prefix_to_turn(spec, player=self_player, mode=opts["mode"])
        if adv.get("status") == "OK":
            lr = find_lethal(
                {"spec": spec, "prefix": adv.get("prefix", [])},
                player=self_player, search_budget=opts["lethal_budget"],
                information_mode=opts.get("information", "public_info"),
                mode=opts["mode"])
            rec["lethal"] = {
                "status": lr["status"], "lethal": lr.get("lethal"),
                "search": lr.get("search"),
                "route_zh": lr.get("route_zh"),
                "replay_ok": (lr.get("replay_check") or {}).get("ok")}
        else:
            rec["lethal"] = {"status": "PREFIX_" + str(adv.get("status"))}
    return rec


def _write_outputs(out_dir, samples):
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "samples.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump({"schema": "r16_duel_batch_v1", "samples": samples},
                  fh, ensure_ascii=False, indent=1, default=str)
    rows = []
    for s in samples:
        w = s.get("win_event") or {}
        rows.append({
            "seed": s["seed"], "self_player": s["self_player"],
            "status": s["status"], "winner": w.get("player"),
            "win_reason": w.get("reason"),
            "turns": sum(1 for e in s["events"] if e["kind"] == "new_turn"),
            "actions": len(s["actions"]),
            "replay_ok": s["replay_consistency"].get("ok"),
            "lethal_status": (s.get("lethal") or {}).get("status"),
            "elapsed_sec": s["elapsed_sec"],
        })
    with open(os.path.join(out_dir, "samples.csv"), "w", encoding="utf-8",
              newline="") as fh:
        if rows:
            w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)


def run_duel(args):
    self_deck = deck_ops.find_key(args.self_deck)
    opp_deck = deck_ops.find_key(args.opp_deck)
    seeds = parse_seeds(args.seeds)
    out_dir = args.out or os.path.join(DEFAULT_OUT, "duel")
    os.makedirs(out_dir, exist_ok=True)
    sample_path = os.path.join(out_dir, "samples.json")
    saved = {}
    if args.resume and os.path.exists(sample_path):
        with open(sample_path, encoding="utf-8") as fh:
            data = json.load(fh)
        saved = {s["seed"]: s for s in data.get("samples", [])}
    todo = [s for s in seeds if not (args.resume and s in saved)]
    opts = {
        "max_turns": args.max_turns, "max_prompts": args.max_prompts,
        "self_policy": args.self_policy, "opp_policy": args.opp_policy,
        "mode": args.mode, "strict_scripts": args.strict_scripts,
        "lethal_budget": args.lethal_budget, "information": args.info,
    }
    sp = 0 if args.turn_order == "first" else 1
    payloads = [(self_deck, opp_deck, s, sp, opts) for s in todo]
    if args.workers > 1 and len(payloads) > 1:
        with cf.ProcessPoolExecutor(max_workers=args.workers) as pool:
            got = list(pool.map(_duel_one, payloads))
    else:
        got = [_duel_one(p) for p in payloads]
    for rec in got:
        saved[rec["seed"]] = rec
    samples = [saved[k] for k in sorted(saved)]
    _write_outputs(out_dir, samples)
    print(json.dumps({
        "out_dir": out_dir, "samples": len(samples),
        "new": len(got),
        "statuses": {s: sum(1 for x in samples if x["status"] == s)
                     for s in sorted({x["status"] for x in samples})},
        "replay_failures": sum(1 for x in samples
                               if not x["replay_consistency"].get("ok")),
        "fallback_scripts": sorted({c for x in samples
                                    for c in x["fallback_scripts"]}),
    }, ensure_ascii=False, indent=1, default=str))
    return 0


def main(argv=None):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd")
    sp = sub.add_parser("suite")
    sp.add_argument("--out", default=DEFAULT_OUT)
    sp.add_argument("--sections", default="")
    dp = sub.add_parser("duel")
    dp.add_argument("--self-deck", required=True)
    dp.add_argument("--opp-deck", required=True)
    dp.add_argument("--seeds", default="1-5")
    dp.add_argument("--turn-order", default="second",
                    choices=["first", "second"])
    dp.add_argument("--max-turns", type=int, default=3)
    dp.add_argument("--max-prompts", type=int, default=400)
    dp.add_argument("--self-policy", default="greedy")
    dp.add_argument("--opp-policy", default="greedy")
    dp.add_argument("--mode", default="v2", choices=["v2", "lua"])
    dp.add_argument("--strict-scripts", action="store_true")
    dp.add_argument("--lethal-budget", type=int, default=0)
    dp.add_argument("--info", default="public_info")
    dp.add_argument("--workers", type=int, default=1)
    dp.add_argument("--resume", action="store_true")
    dp.add_argument("--out", default=None)
    args = ap.parse_args(argv)
    if args.cmd == "suite" or args.cmd is None:
        secs = [x for x in getattr(args, "sections", "").split(",") if x]
        res = run_suite(getattr(args, "out", DEFAULT_OUT), secs or None)
        print(json.dumps({"elapsed_sec": res["elapsed_sec"],
                          "errors": res["errors"]}))
        return 0
    if args.cmd == "duel":
        return run_duel(args)
    ap.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
