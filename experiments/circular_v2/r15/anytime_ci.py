"""Optional-stopping demonstration: naive fixed CI vs anytime-valid CI."""
import random

from . import common


def _excludes(ci, p0):
    return ci[0] is not None and not (ci[0] <= p0 <= ci[1])


def run(out_dir=None, verbose=True, trials=600, max_n=200, look_every=10,
        alpha=0.05, seed=12345):
    rnd = random.Random(seed)
    naive_hits = 0
    any_hits = 0
    final_naive_hits = 0
    first_naive_n = []
    for _t in range(trials):
        k = 0
        hit_naive = False
        hit_any = False
        for n in range(1, max_n + 1):
            if rnd.random() < 0.5:
                k += 1
            if n % look_every:
                continue
            if _excludes(common.wilson_ci(k, n, 1.96), 0.5):
                hit_naive = True
                if not first_naive_n:
                    first_naive_n.append(n)
            if _excludes(common.hoeffding_anytime_ci(k, n, alpha), 0.5):
                hit_any = True
        if hit_naive:
            naive_hits += 1
        if hit_any:
            any_hits += 1
        if _excludes(common.wilson_ci(k, max_n, 1.96), 0.5):
            final_naive_hits += 1
    out = {
        "schema": "r15_anytime_ci_demo_v1",
        "null_p": 0.5, "trials": trials, "max_n": max_n,
        "look_every": look_every, "alpha": alpha,
        "naive_repeated_wilson_false_positive_rate": round(naive_hits / trials, 4),
        "naive_fixed_final_false_positive_rate": round(final_naive_hits / trials, 4),
        "anytime_hoeffding_false_positive_rate": round(any_hits / trials, 4),
        "anytime_bound_holds": any_hits / trials <= alpha + 0.02,
        "naive_inflation_note":
            "Repeated looks with a fixed-sample CI inflate type-I error; "
            "the union-bound Hoeffding sequence stays near/below alpha.",
    }
    if out_dir is not None:
        common.write_json(common.ensure_dir(out_dir) / "anytime_ci_demo.json", out)
    if verbose:
        print("anytime demo:", out["naive_repeated_wilson_false_positive_rate"],
              out["naive_fixed_final_false_positive_rate"],
              out["anytime_hoeffding_false_positive_rate"])
    return out
