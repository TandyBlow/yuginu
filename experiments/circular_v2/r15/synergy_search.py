"""R15 K search helpers: semantic guidance, single-contribution and random orders."""
from collections import Counter
import random

from .autobuild_core import eval_exact_reference

BASE_D = ("big", "big", "big", "burn2", "burn2", "starter")
OPPONENT = {"res": 2, "big": 1, "burn2": 1, "neg": 1}
HAND_SIZE, HORIZON, LP = 3, 2, 2000
CANDIDATES = ("syn_a", "syn_b", "syn_c", "pair_a", "pair_b",
              "catalyst", "reactor", "draw2", "altwin", "search_start")
# Structural legality requirements from ref_resolve (not strength weights).
REQUIRES = {"syn_a": "syn_b", "syn_c": "syn_b",
            "pair_a": "pair_b", "reactor": "catalyst"}
PROVIDES = {"syn_b": "syn_b", "pair_b": "pair_b", "catalyst": "catalyst"}


def _deck_replacing_big(cards):
    c = Counter(BASE_D)
    for card in cards:
        c["big"] -= 1
        if c["big"] == 0:
            del c["big"]
        c[card] += 1
        if c[card] > 3:
            return None
    return tuple(sorted(x for x, n in c.items() for _ in range(n)))


def _w(deck):
    if deck is None:
        return None
    r = eval_exact_reference(deck)
    return {"deck": list(deck), "W": r["W"], "outcomes": r["outcomes"]}


def _family(card):
    for prefix in ("syn_", "pair_", "catalyst", "reactor"):
        if card.startswith(prefix):
            return prefix.rstrip("_")
    return card


def _semantic_score(x, y):
    rx, ry = REQUIRES.get(x), REQUIRES.get(y)
    px, py = PROVIDES.get(x), PROVIDES.get(y)
    if (rx is not None and rx == py) or (ry is not None and ry == px):
        return 3
    if _family(x) == _family(y):
        return 2
    return 1


def _pair_methods(pairs, true_I, true_W, w_base, w_best_pair):
    """Recall/cost curves for four candidate-search strategies (budget k pairs)."""
    good = {p for p in pairs if true_I[p] > 1e-9}
    improving = {p for p in pairs if true_W[p] > w_base + 1e-9}
    ks = [1, 2, 3, 5, 8, 12, 18, 28, len(pairs)]
    orders = {
        "exhaustive": list(pairs),
        "semantic_guided": sorted(
            pairs, key=lambda p: (-_semantic_score(*p), p)),
    }
    # single-card contribution from replacing one big copy by x
    single = {}
    for c in CANDIDATES:
        r = _w(_deck_replacing_big([c]))
        single[c] = round((r["W"] - w_base) if r else -1.0, 10)
    ranked = sorted(CANDIDATES, key=lambda c: (-single[c], c))
    half = len(ranked) // 2
    high, low = set(ranked[:half]), set(ranked[half:])
    desc = sorted(pairs, key=lambda p: (-(single[p[0]] + single[p[1]]), p))
    hi_pairs = [p for p in desc if p[0] in high and p[1] in high]
    lo_pairs = [p for p in desc if p[0] in low and p[1] in low]
    cross_pairs = [p for p in desc if p not in set(hi_pairs + lo_pairs)]
    # keep negative-single cards searchable; they are not permanently excluded
    orders["single_contribution_no_exclusion"] = (
        hi_pairs + lo_pairs + cross_pairs)
    random_results = {k: [] for k in ks}
    for seed in range(20):
        rnd = random.Random(seed)
        order = list(pairs)
        rnd.shuffle(order)
        for k in ks:
            seen = order[:k]
            rec = len(good & set(seen)) / len(good) if good else 1.0
            imp = len(improving & set(seen)) / len(improving) if improving else 1.0
            best_w = max([true_W[p] for p in seen] + [w_base])
            random_results[k].append((rec, imp, best_w))
    rows = []
    for method, order in orders.items():
        for k in ks:
            seen = order[:k]
            found = good & set(seen)
            imp_found = improving & set(seen)
            rec = len(found) / len(good) if good else 1.0
            imp_rec = len(imp_found) / len(improving) if improving else 1.0
            best_w = max([true_W[p] for p in seen] + [w_base])
            best_p = max(seen, key=lambda p: (true_W[p], p))
            cost = k + (len(CANDIDATES) if method ==
                        "single_contribution_no_exclusion" else 0)
            rows.append({
                "method": method, "budget_pairs": k, "pair_solves": k,
                "total_deck_solves": cost, "good_found": len(found),
                "good_total": len(good), "recall": round(rec, 6),
                "recall_improving_pair": round(imp_rec, 6),
                "best_pair_W": best_w, "best_pair": list(best_p),
                "gap_to_best_single_pair": round(w_best_pair - best_w, 10),
            })
    for k in ks:
        vals = random_results[k]
        rec = sum(v[0] for v in vals) / len(vals)
        imp = sum(v[1] for v in vals) / len(vals)
        bw = max(v[2] for v in vals)
        rows.append({
            "method": "random_20_seeds", "budget_pairs": k,
            "pair_solves": k, "total_deck_solves": k,
            "recall": round(rec, 6),
            "recall_improving_pair": round(imp, 6),
            "best_pair_W": bw,
            "gap_to_best_single_pair": round(w_best_pair - bw, 10),
            "seed_mean_recall": round(rec, 6),
            "seed_max_best_W": bw,
        })
    return rows, single, sorted(good), sorted(improving)
