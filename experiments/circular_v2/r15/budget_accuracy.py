"""Accuracy/coverage of budget-limited interval decisions vs exact truth."""
import time

from . import common
from .budget_truth import HAND, HORIZON, LP, OPP, build_truth_set
from .interval_deck import evaluate_interval_deck

FRACTIONS = (1.0, 0.99, 0.95, 0.9, 0.85, 0.8, 0.75, 0.5, 0.2, 0.1,
             0.05, 0.01, 0.005, 0.001)
TOL = 1e-8


def _decide(lo, hi):
    if lo > TOL:
        return 1
    if hi < -TOL:
        return -1
    if abs(lo) <= TOL and abs(hi) <= TOL:
        return 0
    return None


def run_accuracy(truth, verbose=True):
    comps = truth["comparisons"]
    full_time_total = sum(c["full_time0"] + c["full_time1"] for c in comps)
    full_nodes_total = sum(c["full_nodes0"] + c["full_nodes1"] for c in comps)
    rows = []
    t_all = time.perf_counter()
    for f in FRACTIONS:
        t0 = time.perf_counter()
        recs = []
        for c in comps:
            if f >= 1.0:
                b0 = b1 = None
            else:
                b0 = max(0, int(round(c["full_nodes0"] * f)))
                b1 = max(0, int(round(c["full_nodes1"] * f)))
            r0 = evaluate_interval_deck(c["deck0"], OPP, hand_size=HAND,
                                        horizon=HORIZON, lp=LP,
                                        self_rule="max", opp_rule="min",
                                        budget_nodes=b0)
            r1 = evaluate_interval_deck(c["deck1"], OPP, hand_size=HAND,
                                        horizon=HORIZON, lp=LP,
                                        self_rule="max", opp_rule="min",
                                        budget_nodes=b1)
            lo = max(-1.0, r1["L"] - r0["U"])
            hi = min(1.0, r1["U"] - r0["L"])
            dec = _decide(lo, hi)
            truth_sign = c["truth_sign"]
            exact = c["exact_delta"]
            covered = (lo - 1e-8) <= exact <= (hi + 1e-8)
            mid = (lo + hi) / 2.0
            recs.append({
                "id": c["id"], "truth": truth_sign, "decision": dec,
                "lo": lo, "hi": hi, "covered": covered,
                "mid_err": abs(mid - exact),
                "nodes_used": r0["nodes_used"] + r1["nodes_used"],
                "budget_nodes": (c["full_nodes0"] if b0 is None else b0) +
                (c["full_nodes1"] if b1 is None else b1),
                "time": r0["elapsed_sec"] + r1["elapsed_sec"],
                "memo_size": r0["memo_size"] + r1["memo_size"],
            })
        n = len(recs)
        pos = [r for r in recs if r["truth"] == 1]
        neg = [r for r in recs if r["truth"] == -1]
        zero = [r for r in recs if r["truth"] == 0]
        decided = [r for r in recs if r["decision"] is not None]
        dir_dec = [r for r in recs if r["truth"] != 0 and
                   r["decision"] is not None]
        correct_dir = sum(1 for r in dir_dec if r["decision"] == r["truth"])
        wrong_dir = sum(1 for r in dir_dec if r["decision"] != r["truth"])
        eq_dec = [r for r in zero if r["decision"] is not None]
        correct_eq = sum(1 for r in eq_dec if r["decision"] == 0)
        wrong_eq_claim = sum(1 for r in recs if
                             (r["truth"] == 0 and r["decision"] not in (None, 0)) or
                             (r["truth"] != 0 and r["decision"] == 0))
        false_accept = sum(1 for r in neg if r["decision"] == 1)
        false_reject = sum(1 for r in pos if r["decision"] == -1)
        total_time = time.perf_counter() - t0
        row = {
            "fraction": f,
            "n_comparisons": n,
            "truth_counts": {"beneficial": len(pos), "harmful": len(neg),
                             "equivalent": len(zero)},
            "decided_count": len(decided),
            "directional_decided": len(dir_dec),
            "correct_directional": correct_dir,
            "wrong_directional": wrong_dir,
            "equivalent_decided": len(eq_dec),
            "correct_equivalent": correct_eq,
            "wrong_equivalent_claim": wrong_eq_claim,
            "unknown_directional": (len(pos) + len(neg)) - len(dir_dec),
            "unknown_total": n - len(decided),
            "decided_accuracy": round((correct_dir + correct_eq) / len(decided), 6)
            if decided else None,
            "directional_accuracy": round(correct_dir / len(dir_dec), 6)
            if dir_dec else None,
            "directional_coverage": round(len(dir_dec) / (len(pos) + len(neg)), 6)
            if (len(pos) + len(neg)) else None,
            "total_coverage": round(len(decided) / n, 6),
            "false_accept_harmful_count": false_accept,
            "false_accept_harmful_rate": round(false_accept / len(neg), 6)
            if neg else None,
            "false_reject_beneficial_count": false_reject,
            "false_reject_beneficial_rate": round(false_reject / len(pos), 6)
            if pos else None,
            "mean_abs_midpoint_error_all": round(
                sum(r["mid_err"] for r in recs) / n, 6),
            "mean_abs_midpoint_error_decided": round(
                sum(r["mid_err"] for r in decided) / len(decided), 6)
            if decided else None,
            "interval_coverage": round(
                sum(r["covered"] for r in recs) / n, 6),
            "avg_nodes_used": round(sum(r["nodes_used"] for r in recs) / n, 2),
            "avg_budget_nodes": round(sum(r["budget_nodes"] for r in recs) / n, 2),
            "node_fraction": round(sum(r["budget_nodes"] for r in recs) /
                                   full_nodes_total, 6),
            "avg_time_sec": round(sum(r["time"] for r in recs) / n, 5),
            "total_time_sec": round(total_time, 4),
            "avg_memo_size": round(sum(r["memo_size"] for r in recs) / n, 1),
            "speedup_vs_full": round(full_time_total / total_time, 3)
            if total_time > 0 else None,
            "rss_mb": common.rss_mb(),
        }
        rows.append(row)
        if verbose:
            print("budget %.3f%% decided=%d/%d dir_cov=%.3f wrong=%d "
                  "time=%.3fs speedup=%.2f" % (
                      f * 100, len(decided), n, row["directional_coverage"],
                      wrong_dir, total_time, row["speedup_vs_full"]))
    measured_full = next((r["total_time_sec"] for r in rows
                           if r["fraction"] == 1.0), None)
    for r in rows:
        r["speedup_vs_measured_full"] = round(
            measured_full / r["total_time_sec"], 3
        ) if measured_full and r["total_time_sec"] > 0 else None
    out = {
        "schema": "r15_budget_accuracy_v1",
        "fractions": list(FRACTIONS),
        "full_reference_time_sec": round(full_time_total, 4),
        "measured_full_time_sec": measured_full,
        "full_nodes_total": full_nodes_total,
        "rows": rows,
        "soundness_ok": all(r["wrong_directional"] == 0 and
                            r["wrong_equivalent_claim"] == 0 for r in rows),
        "peak_rss_mb": common.peak_rss_mb(),
        "elapsed_sec": round(time.perf_counter() - t_all, 3),
    }
    return out


def run(out_dir=None, truth=None, verbose=True):
    out_dir = common.ensure_dir(out_dir or common.OUT_DIR)
    if truth is None:
        p = out_dir / "budget_truth_set.json"
        truth = common.read_json(p) if p.exists() else build_truth_set(verbose)
    out = run_accuracy(truth, verbose=verbose)
    common.write_json(out_dir / "budget_accuracy.json", out)
    if verbose:
        print("soundness_ok:", out["soundness_ok"], "elapsed",
              out["elapsed_sec"])
    return out
