"""Analysis of R15 autobuild runs against independent exact reference ranking."""
from collections import Counter
import statistics

from .autobuild_core import ALL_DECKS, neighbors
from .autobuild_reference_analysis import (_best_by_copies,
                                           _synergy_analysis,
                                           _support_distinct)

TOL = 1e-9


def _rank_of(w, rows):
    return 1 + sum(1 for r in rows if r["W"] > w + TOL)


def _is_single_local_opt(deck, w, exact_by_deck):
    for n in neighbors(tuple(deck), ALL_DECKS, k=1):
        nw = exact_by_deck.get(tuple(n))
        if nw is not None and nw > w + TOL:
            return False, {"better_neighbor": list(n), "W": nw}
    return True, None


def analyze(rows, jobs, exact_by_deck):
    top = rows[0]
    top_w = top["W"]
    job_summaries = []
    total_evals = 0
    total_accepted = 0
    total_paired = {"trials": 0, "w10_win_to_loss": 0, "w01_loss_to_win": 0,
                    "w11": 0, "w00": 0, "merged": 0}
    for j in jobs:
        proof = j["single_stage"]["proof"]
        stats = j["mixed_stage"]["stats"]
        evals = proof["evaluated"] + stats["budget_evals"]
        total_evals += evals
        steps = j["single_stage"]["steps"] + j["mixed_stage"]["steps"]
        total_accepted += len(steps)
        for s in steps:
            ps = s.get("paired_samples")
            if ps:
                for k in total_paired:
                    total_paired[k] += ps.get(k, 0)
        final = tuple(j["final"])
        w = j["final_W"]
        loc_opt, better = _is_single_local_opt(final, w, exact_by_deck)
        row = next((r for r in rows if tuple(r["deck"]) == final), None)
        job_summaries.append({
            "start_name": j["start_name"], "seed": j["seed"],
            "start_deck": j["start_deck"], "initial_W": j["initial_W"],
            "final_deck": j["final"], "final_W": w,
            "gain": round(w - j["initial_W"], 10),
            "reference_top_W": top_w,
            "gap_to_global_opt": round(top_w - w, 10),
            "reference_rank": _rank_of(w, rows),
            "is_global_optimum": w >= top_w - TOL,
            "is_single_swap_local_opt": loc_opt,
            "better_neighbor": better,
            "accepted_steps": len(steps),
            "candidate_evaluations": evals,
            "enumeration_fraction_pct": round(
                100.0 * evals / len(rows), 3),
            "proof_counts": proof, "mixed_stats": stats,
            "final_outcomes": row["outcomes"] if row else None,
            "elapsed_sec": j["elapsed_sec"],
        })
    random_jobs = [x for x in job_summaries
                   if x["start_name"].startswith("random_seed_")]
    fixed_jobs = [x for x in job_summaries
                  if not x["start_name"].startswith("random_seed_")]
    seed_stability = {
        "random_start_jobs": len(random_jobs),
        "final_W_values": [x["final_W"] for x in random_jobs],
        "mean_final_W": round(statistics.mean(
            [x["final_W"] for x in random_jobs]), 10) if random_jobs else None,
        "stdev_final_W": round(statistics.pstdev(
            [x["final_W"] for x in random_jobs]), 10) if random_jobs else None,
        "min_final_W": min((x["final_W"] for x in random_jobs), default=None),
        "max_final_W": max((x["final_W"] for x in random_jobs), default=None),
        "distinct_final_decks": len({tuple(x["final_deck"])
                                     for x in random_jobs}),
        "distinct_final_W": len({x["final_W"] for x in random_jobs}),
    }
    return {
        "reference": {
            "legal_decks": len(rows), "top_W": top_w,
            "top_deck": top["deck"],
            "top_counts": dict(sorted(Counter(top["deck"]).items())),
            "top_outcomes": top["outcomes"],
            "count_at_top_W": sum(1 for r in rows if r["W"] >= top_w - TOL),
            "mean_W": round(statistics.mean(r["W"] for r in rows), 10),
            "median_W": round(statistics.median(r["W"] for r in rows), 10),
            "min_W": rows[-1]["W"],
            "top_supports_distinct": _support_distinct(rows, 5),
            "best_by_copies": _best_by_copies(rows),
            "synergy": _synergy_analysis(rows, exact_by_deck),
        },
        "builder": {
            "jobs": job_summaries,
            "fixed_starts": fixed_jobs, "random_starts": random_jobs,
            "total_accepted_steps": total_accepted,
            "total_candidate_evaluations": total_evals,
            "aggregate_enumeration_fraction_pct": round(
                100.0 * total_evals / len(rows), 3),
            "mean_candidate_evaluations_per_job": round(
                total_evals / len(job_summaries), 2),
            "mean_enumeration_fraction_pct": round(
                100.0 * total_evals / len(job_summaries) / len(rows), 3),
            "local_optima_distinct_decks": len(
                {tuple(x["final_deck"]) for x in job_summaries}),
            "single_local_opt_count": sum(
                1 for x in job_summaries if x["is_single_swap_local_opt"]),
            "global_opt_count": sum(
                1 for x in job_summaries if x["is_global_optimum"]),
            "paired_diagnostics_total": total_paired,
            "seed_stability": seed_stability,
            "best_final_W": max(x["final_W"] for x in job_summaries),
            "best_final_deck": next(
                x["final_deck"] for x in sorted(
                    job_summaries, key=lambda x: -x["final_W"])),
        },
    }
