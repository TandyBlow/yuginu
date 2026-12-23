"""R15 L Pareto/holdout/counter-deck analysis."""
from .multi_opponent_config import HOLDOUT, OPPONENTS, TOL


def _dominance(a, b):
    """a dominates b on the 6-opponent vector."""
    names = list(OPPONENTS)
    ge = all(a["W"][n] >= b["W"][n] - TOL for n in names)
    gt = any(a["W"][n] > b["W"][n] + TOL for n in names)
    return ge and gt


def _pareto(rows):
    front = []
    for r in rows:
        if not any(_dominance(o, r) for o in rows if o is not r):
            front.append(r)
    return front


def _pearson(xs, ys):
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    num = sum((a - mx) * (b - my) for a, b in zip(xs, ys))
    dx = sum((a - mx) ** 2 for a in xs) ** 0.5
    dy = sum((b - my) ** 2 for b in ys) ** 0.5
    return 0.0 if dx == 0 or dy == 0 else num / (dx * dy)


def _analyze(rows):
    names = list(OPPONENTS)
    train = [n for n in names if n != HOLDOUT]
    by_opp = {}
    for n in names:
        best = max(r["W"][n] for r in rows)
        best_decks = [r for r in rows if abs(r["W"][n] - best) <= TOL]
        rep = best_decks[0]
        by_opp[n] = {
            "max_W": best, "n_optimal_decks": len(best_decks),
            "best_deck": rep["deck"], "best_vector": rep["W"],
            "best_mean_all": rep["mean_W"], "best_min_all": rep["min_W"],
        }
    dist_all = max(rows, key=lambda r: (r["mean_W"], r["deck"]))
    robust_all = max(rows, key=lambda r: (r["min_W"], r["mean_W"], r["deck"]))
    dist_train = max(rows, key=lambda r: (
        sum(r["W"][n] for n in train) / len(train), r["deck"]))
    robust_train = max(rows, key=lambda r: (
        min(r["W"][n] for n in train),
        sum(r["W"][n] for n in train) / len(train), r["deck"]))
    front = _pareto(rows)
    corr = {}
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            corr[a + "|" + b] = round(_pearson(
                [r["W"][a] for r in rows], [r["W"][b] for r in rows]), 4)
    counter = {}
    for a in names:
        da = by_opp[a]["best_deck"]
        row = next(r for r in rows if r["deck"] == da)
        counter[a] = {
            "vector": row["W"],
            "worst_opponent": min(names, key=lambda n: row["W"][n]),
            "worst_W": min(row["W"].values()),
            "mean_W": row["mean_W"],
        }
    fixed_single = {}
    for fixed in names:
        da = by_opp[fixed]["best_deck"]
        row = next(r for r in rows if r["deck"] == da)
        fixed_single["optimized_on_" + fixed] = row
    return {
        "per_opponent_optima": by_opp,
        "distribution_optimum": dist_all,
        "robust_worst_case_optimum": robust_all,
        "train_distribution_optimum": {
            "train_opponents": train, "deck": dist_train["deck"],
            "train_mean_W": round(sum(dist_train["W"][n] for n in train) /
                                  len(train), 10),
            "holdout_opponent": HOLDOUT,
            "holdout_W": dist_train["W"][HOLDOUT],
            "vector": dist_train["W"],
        },
        "train_robust_optimum": {
            "train_opponents": train, "deck": robust_train["deck"],
            "train_min_W": min(robust_train["W"][n] for n in train),
            "holdout_opponent": HOLDOUT,
            "holdout_W": robust_train["W"][HOLDOUT],
            "vector": robust_train["W"],
        },
        "pareto_front_size": len(front),
        "pareto_front_top_by_mean": sorted(
            [{"deck": r["deck"], "vector": r["W"], "min_W": r["min_W"],
              "mean_W": r["mean_W"]} for r in front],
            key=lambda r: (-r["mean_W"], r["deck"]))[:15],
        "pairwise_pearson_correlation": corr,
        "counter_decks": counter,
        "fixed_single_opponent_vectors": {
            k: {"deck": v["deck"], "W": v["W"], "min_W": v["min_W"],
                "mean_W": v["mean_W"]}
            for k, v in fixed_single.items()},
        "best_per_opponent_distinct_decks": len({
            tuple(v["best_deck"]) for v in by_opp.values()}),
        "opponents_distinct": len({tuple(sorted(d.items()))
                                   for d in OPPONENTS.values()}),
    }


