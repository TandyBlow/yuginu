"""Custom single-deck CLI evaluation with replacements for R15."""
import json
from pathlib import Path
import time

from . import common


def _parse_counts(text):
    p = Path(text)
    if p.exists():
        obj = common.read_json(p)
        return {str(k): int(v) for k, v in obj.items()
                if isinstance(v, (int, float))}
    try:
        obj = json.loads(text)
        if isinstance(obj, dict):
            return {str(k): int(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return {str(k): obj.count(k) for k in set(obj)}
    except Exception:
        pass
    out = {}
    for part in text.split(","):
        part = part.strip()
        if not part:
            continue
        if ":" in part:
            k, v = part.rsplit(":", 1)
            out[k.strip()] = out.get(k.strip(), 0) + int(v)
        else:
            out[part] = out.get(part, 0) + 1
    return out


def _parse_pool(text):
    p = Path(text)
    if p.exists():
        obj = common.read_json(p)
        if isinstance(obj, list):
            return [str(x) for x in obj]
        if isinstance(obj, dict) and isinstance(obj.get("pool"), list):
            return [str(x) for x in obj["pool"]]
    try:
        obj = json.loads(text)
        if isinstance(obj, list):
            return [str(x) for x in obj]
    except Exception:
        pass
    return [x.strip() for x in text.split(",") if x.strip()]


def _parse_rules(text):
    a, b = (text.split("/", 1) + ["min"])[:2] if "/" in text else (text, "min")
    imap = {"max": "max", "min": "min", "optimal": "max",
            "minimax": "min", "greedy": "greedy", "random": "random"}
    pmap = {"max": "optimal", "min": "minimax", "optimal": "optimal",
            "minimax": "minimax", "greedy": "greedy", "random": "random"}
    return imap.get(a, "max"), imap.get(b, "min"), pmap.get(a, "optimal"), \
        pmap.get(b, "minimax")


def custom_cli(args, out_dir, summary):
    from .autobuild_core import swap_distance
    from .interval_deck import evaluate_interval_deck
    from .ref_solver import evaluate_opening

    t0 = time.perf_counter()
    deck = _parse_counts(args.initial_deck)
    opp = _parse_counts(args.opponent) if args.opponent else {
        "res": 2, "big": 1, "burn2": 1, "neg": 1}
    hand = args.hand_size or 3
    horizon = args.horizon if args.horizon is not None else 2
    lp = args.lp if args.lp is not None else 2000
    sr, orule, sp, op = _parse_rules(args.rules or "max/min")
    budget = args.budget if args.budget is not None else None
    allocation = args.order or "mass"
    exact = evaluate_opening(deck, opp, hand_size=hand, horizon=horizon, lp=lp,
                             self_policy=sp, opp_policy=op)
    iv = evaluate_interval_deck(
        deck, opp, hand_size=hand, horizon=horizon, lp=lp,
        self_rule=sr, opp_rule=orule, budget_nodes=budget,
        allocation=allocation, seed=args.seed)
    out = {
        "schema": "r15_custom_cli_v1",
        "config": {"deck": deck, "opponent": opp, "hand_size": hand,
                   "horizon": horizon, "lp": lp, "rules": args.rules,
                   "order": allocation, "budget": budget, "seed": args.seed,
                   "replacements": args.replacements, "target": args.target,
                   "q": args.q},
        "exact": {k: round(exact[k], 10) for k in
                  ("p_self_win", "p_opp_win", "p_draw", "p_unresolved",
                   "p_target_resolved")},
        "interval": {k: iv[k] for k in
                     ("L", "U", "width", "exact", "complete", "nodes_used",
                      "budget_nodes", "memo_hits", "memo_size")},
        "contains_exact": iv["L"] - 1e-8 <= exact["p_self_win"] <= iv["U"] + 1e-8,
    }
    if args.target is not None:
        q = args.q if args.q is not None else 0.0
        out["target_check"] = {
            "target": args.target, "q": q,
            "p_target_resolved": round(exact["p_target_resolved"], 10),
            "feasible": exact["p_target_resolved"] >= q - 1e-9,
            "in_deck": deck.get(args.target, 0),
        }
    if args.replacements and args.pool:
        pool = _parse_pool(args.pool)
        n = sum(deck.values())
        decks = []

        def rec(i, left, cur):
            if i == len(pool) - 1:
                if left <= 3:
                    d = dict(cur)
                    if left:
                        d[pool[i]] = left
                    tup = tuple(sorted(x for k, v in d.items()
                                       for x in [k] * v))
                    decks.append(tup)
                return
            for c in range(min(3, left) + 1):
                if c:
                    cur[pool[i]] = c
                rec(i + 1, left - c, cur)
                cur.pop(pool[i], None)

        rec(0, n, {})
        base = tuple(sorted(x for k, v in deck.items() for x in [k] * v))
        cands = []
        for tup in sorted(set(decks)):
            if tup == base:
                continue
            dist = swap_distance(base, tup)
            if dist > args.replacements:
                continue
            dc = _parse_counts(",".join(tup))
            r = evaluate_interval_deck(
                dc, opp, hand_size=hand, horizon=horizon, lp=lp,
                self_rule=sr, opp_rule=orule, budget_nodes=budget,
                allocation=allocation, seed=args.seed)
            cands.append({"deck": list(tup), "distance": dist,
                          "L": r["L"], "U": r["U"], "exact": r["exact"],
                          "nodes_used": r["nodes_used"]})
        cands.sort(key=lambda x: (-x["L"], x["U"], x["deck"]))
        out["replacement_search"] = {
            "pool": pool, "pool_legal_size": len(set(decks)),
            "candidate_count": len(cands), "top": cands[:15],
        }
    out["elapsed_sec"] = round(time.perf_counter() - t0, 4)
    common.write_json(out_dir / "custom_cli.json", out)
    summary["stages_run"].append("custom")
    summary["stage_times"]["custom"] = out["elapsed_sec"]
    print("custom exact W=%.6f interval=[%.6f,%.6f] elapsed=%.3fs" %
          (exact["p_self_win"], iv["L"], iv["U"], out["elapsed_sec"]))
    return out


