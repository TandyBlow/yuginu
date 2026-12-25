"""Run every R25.7 computation and persist JSON results under r257_results."""
import time

from experiments.circular_v2.r257 import audit_r256, cases_run, compare
from experiments.circular_v2.r257 import counterexamples, paths as P
from experiments.circular_v2.r257 import related_cards, toy_experiments


def run_all(skip_audit=False):
    t0 = time.time()
    out = {}
    out["toy_experiments"] = toy_experiments.run_all()
    P.write_json(P.OUT / "toy_experiments.json", out["toy_experiments"])
    if skip_audit and (P.OUT / "audit_r256.json").exists():
        out["audit_skipped"] = True
    else:
        out["audit"] = audit_r256.run_all(write=True)
    out["cases"] = cases_run.run_all()
    out["related_cards"] = related_cards.run_all(write=True)
    out["compare"] = compare.run_all(write=True)
    out["counterexamples"] = counterexamples.run_all()
    out["elapsed_s"] = round(time.time() - t0, 2)
    return out


if __name__ == "__main__":
    r = run_all()
    print("cases_all_verified", r["cases"].get("all_verified"))
    print("elapsed_s", r["elapsed_s"])
