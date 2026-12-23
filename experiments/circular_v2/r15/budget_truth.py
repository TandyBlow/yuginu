"""Build a small exact truth set of single-card replacement comparisons."""
import time

from . import common
from .interval_deck import evaluate_interval_deck
from .ref_solver import evaluate_opening

POOL = ["starter", "starter2", "big", "res", "res2", "burn2", "draw2", "blank"]
OPP = {"res": 1, "burn2": 1, "neg": 1, "blank": 2}
DECK_SIZE = 5
CAP = 2
HAND = 2
HORIZON = 2
LP = 2000


def enumerate_decks(pool=POOL, n=DECK_SIZE, cap=CAP):
    out = []

    def rec(i, left, cur):
        if i == len(pool):
            if left == 0 and cur:
                out.append({k: v for k, v in cur.items() if v > 0})
            return
        name = pool[i]
        for c in range(min(cap, left) + 1):
            if c:
                cur[name] = c
            rec(i + 1, left - c, cur)
            if c:
                del cur[name]

    rec(0, n, {})
    return out


def _key(deck):
    return tuple(sorted((k, int(v)) for k, v in deck.items() if v > 0))


def _swap_pairs(decks, cap=CAP):
    by_key = {_key(d): d for d in decks}
    pairs = {}
    for d in decks:
        k1 = _key(d)
        for a in list(d):
            for b in sorted(set(POOL)):
                if b == a:
                    continue
                d2 = dict(d)
                d2[a] -= 1
                if d2[a] == 0:
                    del d2[a]
                d2[b] = d2.get(b, 0) + 1
                if d2.get(b, 0) > cap:
                    continue
                k2 = _key(d2)
                if k2 in by_key:
                    pair_key = tuple(sorted([k1, k2]))
                    if pair_key not in pairs:
                        pairs[pair_key] = (a, b)
    return pairs


def _pick_quantiles(items, n):
    if len(items) <= n:
        return list(items)
    out = []
    for i in range(n):
        idx = int((i + 0.5) * len(items) / n)
        out.append(items[min(idx, len(items) - 1)])
    return out


def build_truth_set(verbose=False):
    t0 = time.perf_counter()
    decks = enumerate_decks()
    W = {}
    for d in decks:
        r = evaluate_opening(d, OPP, hand_size=HAND, horizon=HORIZON, lp=LP,
                             self_policy="optimal", opp_policy="minimax")
        W[_key(d)] = r["p_self_win"]
    pairs = _swap_pairs(decks)
    pos, neg, zero = [], [], []
    for (k1, k2), (a, b) in pairs.items():
        delta = W[k2] - W[k1]
        rec = {"k1": k1, "k2": k2, "remove_card": a, "add_card": b,
               "exact_delta": round(delta, 10)}
        if delta > 1e-9:
            pos.append(rec)
        elif delta < -1e-9:
            neg.append(rec)
        else:
            zero.append(rec)
    pos.sort(key=lambda r: r["exact_delta"])
    neg.sort(key=lambda r: r["exact_delta"])
    sel_pos = _pick_quantiles(pos, 8)
    sel_neg = _pick_quantiles(neg, 8)
    preferred = [r for r in zero if {r["remove_card"], r["add_card"]} ==
                 {"starter", "starter2"}]
    sel_zero = _pick_quantiles(preferred if len(preferred) >= 4 else zero, 4)
    selected = sel_pos + sel_neg + sel_zero
    selected.sort(key=lambda r: (r["exact_delta"], r["k1"], r["k2"]))
    truth = []
    for idx, rec in enumerate(selected):
        d0 = {k: v for k, v in rec["k1"]}
        d1 = {k: v for k, v in rec["k2"]}
        full0 = evaluate_interval_deck(d0, OPP, hand_size=HAND,
                                       horizon=HORIZON, lp=LP,
                                       self_rule="max", opp_rule="min")
        full1 = evaluate_interval_deck(d1, OPP, hand_size=HAND,
                                       horizon=HORIZON, lp=LP,
                                       self_rule="max", opp_rule="min")
        ok = (abs(full0["L"] - W[rec["k1"]]) < 1e-9 and
              abs(full1["L"] - W[rec["k2"]]) < 1e-9 and full0["exact"] and
              full1["exact"])
        truth.append({
            "id": idx, "deck0": d0, "deck1": d1,
            "remove_card": rec["remove_card"], "add_card": rec["add_card"],
            "exact_W0": round(W[rec["k1"]], 10),
            "exact_W1": round(W[rec["k2"]], 10),
            "exact_delta": rec["exact_delta"],
            "truth_sign": (1 if rec["exact_delta"] > 1e-9 else
                           (-1 if rec["exact_delta"] < -1e-9 else 0)),
            "full_nodes0": full0["nodes_used"],
            "full_nodes1": full1["nodes_used"],
            "full_solve_ok": ok,
            "full_time0": full0["elapsed_sec"],
            "full_time1": full1["elapsed_sec"],
        })
    summary = {
        "schema": "r15_budget_truth_v1",
        "pool": POOL, "deck_size": DECK_SIZE, "cap": CAP,
        "opponent": OPP, "hand_size": HAND, "horizon": HORIZON, "lp": LP,
        "profile": "self=max W, opp=min W (perfect-info minimax, no future peek)",
        "legal_decks_enumerated": len(decks),
        "swap_pairs_total": len(pairs),
        "positive_pairs": len(pos), "negative_pairs": len(neg),
        "zero_delta_pairs": len(zero),
        "selected_counts": {"positive": len(sel_pos), "negative": len(sel_neg),
                            "equivalent": len(sel_zero)},
        "comparisons": truth,
        "all_full_solves_match_exact": all(r["full_solve_ok"] for r in truth),
        "build_elapsed_sec": round(time.perf_counter() - t0, 3),
    }
    if verbose:
        print("truth set:", len(truth), "pairs; build", summary["build_elapsed_sec"], "s")
    return summary


def run(out_dir=None, verbose=True):
    out_dir = common.ensure_dir(out_dir or common.OUT_DIR)
    out = build_truth_set(verbose=verbose)
    common.write_json(out_dir / "budget_truth_set.json", out)
    return out
