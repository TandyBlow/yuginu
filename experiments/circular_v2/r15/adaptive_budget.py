"""Adaptive node-budget allocation across paired opening-state samples."""
import random
import time

from . import common
from .adaptive_samples import build_samples
from .interval_core import solve_interval

TOL = 1e-9
STRATEGIES = ("fixed_order", "random", "widest_interval", "prob_mass",
              "decision_relevant", "width_per_cost")
TARGETS = (0.1, 0.25, 0.5, 1.0, 1.5, 2.0, 2.5)


class _SampleAlloc:
    def __init__(self, sample):
        self.s = sample
        self.memo0, self.memo1 = {}, {}
        self.b0 = self.b1 = 0
        self.L0 = self.L1 = 0.0
        self.U0 = self.U1 = 1.0
        self.last_cost = 1
        self.done = False
        self.refinements = 0

    def bounds(self):
        lo = max(-1.0, self.L1 - self.U0)
        hi = min(1.0, self.U1 - self.L0)
        return lo, hi

    def refine(self, step=2):
        if self.done:
            return 0
        self.b0 += step
        self.b1 += step
        r0 = solve_interval(self.s["state0"], "greedy", "greedy",
                             budget_nodes=self.b0, memo=self.memo0)
        r1 = solve_interval(self.s["state1"], "greedy", "greedy",
                             budget_nodes=self.b1, memo=self.memo1)
        cost = r0["stats"]["nodes"] + r1["stats"]["nodes"]
        self.L0, self.U0 = r0["L"], r0["U"]
        self.L1, self.U1 = r1["L"], r1["U"]
        self.last_cost = max(1, cost)
        self.refinements += 1
        if abs(self.U0 - self.L0) <= 1e-12 and abs(self.U1 - self.L1) <= 1e-12:
            self.done = True
        return cost


def _overall(allocs):
    lo = sum(a.s["weight"] * a.bounds()[0] for a in allocs)
    hi = sum(a.s["weight"] * a.bounds()[1] for a in allocs)
    return lo, hi


def _choose(strategy, allocs, ptr, rnd):
    active = [i for i, a in enumerate(allocs) if not a.done]
    if not active:
        return None
    if strategy == "fixed_order":
        for k in range(len(allocs)):
            i = (ptr + k) % len(allocs)
            if not allocs[i].done:
                return i, (i + 1) % len(allocs)
        return None, ptr
    if strategy == "random":
        return rnd.choice(active), ptr
    if strategy == "widest_interval":
        i = max(active, key=lambda j: (allocs[j].bounds()[1] -
                                       allocs[j].bounds()[0], -j))
        return i, ptr
    if strategy == "prob_mass":
        i = max(active, key=lambda j: (allocs[j].s["weight"], -j))
        return i, ptr
    if strategy == "width_per_cost":
        i = max(active, key=lambda j: (
            allocs[j].s["weight"] *
            (allocs[j].bounds()[1] - allocs[j].bounds()[0]) /
            allocs[j].last_cost, -j))
        return i, ptr
    if strategy == "decision_relevant":
        lo, hi = _overall(allocs)
        if lo > TOL or hi < -TOL:
            return None, ptr
        aim_positive = (-lo) <= hi
        cand = []
        for j in active:
            w = allocs[j].s["weight"]
            l, h = allocs[j].bounds()
            drag = (l <= 0.0) if aim_positive else (h >= 0.0)
            if drag:
                cand.append(j)
        pool = cand if cand else active
        i = max(pool, key=lambda j: (
            allocs[j].s["weight"] *
            (allocs[j].bounds()[1] - allocs[j].bounds()[0]) /
            allocs[j].last_cost, -j))
        return i, ptr
    raise ValueError("unknown strategy " + str(strategy))


def _run_strategy(samples, strategy, target_nodes, step=2, seed=0):
    t0 = time.perf_counter()
    allocs = [_SampleAlloc(s) for s in samples]
    rnd = random.Random(seed)
    ptr = 0
    spent = 0
    picks = 0
    while spent < target_nodes:
        ch = _choose(strategy, allocs, ptr, rnd)
        if ch is None:
            break
        idx, ptr = ch
        if idx is None:
            break
        spent += allocs[idx].refine(step=step)
        picks += 1
        if picks > 100000:
            raise RuntimeError("allocation loop did not terminate")
    lo, hi = _overall(allocs)
    ex = samples[0]["_exact_delta"]
    proven = 1 if lo > TOL else (-1 if hi < -TOL else 0)
    truth = 1 if ex > TOL else (-1 if ex < -TOL else 0)
    return {
        "strategy": strategy, "target_nodes": int(target_nodes),
        "spent_nodes": spent, "refinements": picks,
        "overall_L": round(lo, 10), "overall_U": round(hi, 10),
        "width": round(hi - lo, 10),
        "proven_sign": proven, "truth_sign": truth,
        "proven_correct": proven == 0 or proven == truth,
        "contains_exact_delta": lo - 1e-8 <= ex <= hi + 1e-8,
        "samples_done": sum(1 for a in allocs if a.done),
        "samples_total": len(allocs),
        "elapsed_sec": round(time.perf_counter() - t0, 5),
    }


def run(out_dir=None, verbose=True):
    out_dir = common.ensure_dir(out_dir or common.OUT_DIR)
    built = build_samples(verbose=False)
    samples = built["samples"]
    ex = built["exact_delta"]
    for s in samples:
        s["_exact_delta"] = ex
    full_cost = built["full_cost_total_nodes"]
    rows = []
    for target_frac in TARGETS:
        target = full_cost * target_frac
        for strat in STRATEGIES:
            r = _run_strategy(samples, strat, target, step=2, seed=7)
            r["target_fraction"] = target_frac
            rows.append(r)
            if verbose:
                print("%-18s f=%.2f spent=%d width=%.4f proven=%s done=%d/%d" % (
                    strat, target_frac, r["spent_nodes"], r["width"],
                    r["proven_sign"], r["samples_done"], r["samples_total"]))
    compact = [{k: v for k, v in s.items() if not k.startswith("state")}
               for s in samples]
    out = {
        "schema": "r15_adaptive_budget_v1",
        "config": built["config"], "n_samples": len(samples),
        "unique_state_pairs": built["unique_state_pairs"],
        "weight_values": built["weight_values"],
        "full_cost_total_nodes": full_cost,
        "exact_delta": ex, "exact_W0": built["exact_W0"],
        "exact_W1": built["exact_W1"],
        "targets": list(TARGETS), "strategies": list(STRATEGIES),
        "rows": rows,
        "all_intervals_cover_exact": all(r["contains_exact_delta"] for r in rows),
        "all_proven_correct": all(r["proven_correct"] for r in rows),
        "sample_summaries": compact,
    }
    common.write_json(out_dir / "adaptive_budget.json", out)
    return out
