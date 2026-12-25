"""Performance and budget-curve orchestrator for R25 discovery."""
import time
import tracemalloc

from . import constraints as C
from . import decks_r25 as DR
from . import discover_plan as DP
from . import discover_score as SC
from . import engine_samples as ES
from . import paths
from . import perf_bench as PB
from . import zhanji_constraints as ZC

BUDGETS = PB.BUDGETS


def run():
    t0 = time.perf_counter()
    cases = PB.cases()
    decks = {k: v[0] for k, v in cases.items()}
    nat = PB.nat_hands()
    scan = paths.read_json(paths.OUT / "v2_scan_summary.json")
    out = {"schema": "r25_perf_v1", "budgets": list(BUDGETS)}
    out["full_v2_scan"] = {
        "cards_scanned": scan["cards_scanned"],
        "elapsed_s": scan["elapsed_s"],
        "cards_per_s": round(scan["cards_scanned"]
                             / max(scan["elapsed_s"], 1e-6), 1)}
    out["extraction_sample"] = PB.extraction_bench()
    dt0 = time.perf_counter()
    for dn, hand_list in nat.items():
        deck = DR.read_ydk(decks[dn])
        for h in hand_list[:100]:
            SC.demand_cards(deck, h, 6)
    out["reverse_demand_100_hands_ms"] = round(
        (time.perf_counter() - dt0) * 1000, 2)
    out["natural_100"] = PB.natural(decks, nat)
    out["budget_curve"] = PB.curve(cases)
    out["competition_vs_plain"] = PB.competition(cases)
    dt0 = time.perf_counter()
    for _ in range(20):
        C.solve(ZC.base_scenario(), "resolved")
    out["constraint_solve_ms"] = round(
        (time.perf_counter() - dt0) * 1000 / 20, 3)
    dt0 = time.perf_counter()
    zc = ZC.run()
    out["zhanji_counterfactual_9_variants_ms"] = round(
        (time.perf_counter() - dt0) * 1000, 2)
    out["zhanji_counterfactual_values"] = {
        k: v["resolved"] for k, v in zc.items()}
    dt0 = time.perf_counter()
    eng = ES.run()
    out["engine_samples_rerun_s"] = round(time.perf_counter() - dt0, 3)
    out["engine_samples_reported_s"] = eng["zhanji"]["elapsed_s"]
    tracemalloc.start()
    d = DR.read_ydk(decks["zhanji"])
    h = cases["zhanji"][1]["five_card_combo"]
    DP.discover(d, h, target_units=6, budget=500)
    cur, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    out["peak_memory_mb"] = round(peak / (1024 * 1024), 2)
    out["r24_baseline_note"] = (
        "R24 effective rates from r24_corrected.json; no semantic guidance "
        "baseline is mode A")
    out["elapsed_s"] = round(time.perf_counter() - t0, 3)
    paths.write_json(paths.OUT / "terminal_performance.json", out)
    return out


if __name__ == "__main__":
    d = run()
    print("scan", d["full_v2_scan"])
    print("extract", d["extraction_sample"])
    print("demand100ms", d["reverse_demand_100_hands_ms"])
    print("natural", d["natural_100"])
    for dn, rows in d["budget_curve"].items():
        for b, r in rows.items():
            print(" ", dn, b, r)
    print("competition", d["competition_vs_plain"])
    print("constraint_ms", d["constraint_solve_ms"],
          "zf_ms", d["zhanji_counterfactual_9_variants_ms"],
          "engine_s", d["engine_samples_rerun_s"],
          "mem_mb", d["peak_memory_mb"], "total", d["elapsed_s"])
