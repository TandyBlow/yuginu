"""R10 full card exchange matrix and focus-card 0->1/1->2/2->3 marginals."""
import json
import multiprocessing as mp
import os
import time
from pathlib import Path

from ..r9 import deck_config
from . import exchange_core as XC, exchange_out as XO, identity

OUT = Path(__file__).resolve().parent.parent / "r10_results" / "exchange"
REOPT = Path(__file__).resolve().parent.parent / "r10_results" / "reoptimize" / "decks.json"


def _base_decks():
    data = json.loads(REOPT.read_text(encoding="utf-8"))
    cands = data["candidates"]
    names = ["original", "program_r9"]
    for n in ("corrected_consistency", "expanded_full"):
        if n in cands:
            names.append(n)
    return names, {n: {int(k): int(v) for k, v in
                       cands[n]["main_counts"].items()} for n in names}


def _universe():
    part = deck_config.partition()
    codes = set(int(x) for x in part["fixed_counts"])
    codes |= set(int(x) for x in part["variable_codes"])
    names, bases = _base_decks()
    for d in bases.values():
        codes |= set(d)
    return sorted(codes)


def run(out_dir=None, processes=None):
    out_dir = Path(out_dir or OUT)
    out_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    names, bases = _base_decks()
    universe = _universe()
    metrics_keys = set()
    base_keys = {}
    for n, d in bases.items():
        base_keys[n] = XC.deck_key(d)
    tasks = set()
    matrix_defs, marginal_defs = [], []
    for name in names:
        deck = bases[name]
        orig = name == "original"
        tasks.add((base_keys[name], orig))
        for b in sorted(deck):
            for a in universe:
                if a == b or deck.get(a, 0) >= 3:
                    continue
                tgt = XC.swap(deck, a, b)
                if tgt is None:
                    continue
                tk = XC.deck_key(tgt)
                tasks.add((tk, orig))
                matrix_defs.append({"base": name, "added": a,
                                    "removed": b, "target": tk,
                                    "orig": orig})
        for focus, label in XC.FOCUS:
            for k in (0, 1, 2):
                ref, release = XC.build_ref(deck, focus, k)
                if ref is None:
                    continue
                rk = XC.deck_key(ref)
                tasks.add((rk, orig))
                for b in sorted(ref):
                    if b == focus or ref.get(focus, 0) >= 3:
                        continue
                    tgt = XC.swap(ref, focus, b)
                    if tgt is None:
                        continue
                    tk = XC.deck_key(tgt)
                    tasks.add((tk, orig))
                    marginal_defs.append({
                        "base": name, "focus": focus, "label": label,
                        "step": f"{k}->{k + 1}", "released": b,
                        "release_slots": release, "ref_key": rk,
                        "target": tk, "orig": orig})
    task_list = sorted(tasks)
    procs = processes or min(6, os.cpu_count() or 4)
    t_eval = time.perf_counter()
    with mp.get_context("spawn").Pool(procs, initializer=XC.init_worker) as pool:
        vals = dict(pool.map(XC.eval_tuple, task_list, chunksize=4))
    eval_sec = time.perf_counter() - t_eval
    for _, m in vals.items():
        metrics_keys |= set(m)
    metrics_keys = sorted(metrics_keys)
    base_metrics = {}
    for n in names:
        orig = n == "original"
        base_metrics[n] = vals[(base_keys[n], orig)]
    matrix_rows = []
    for d in matrix_defs:
        bm = base_metrics[d["base"]]
        tm = vals[(d["target"], d["orig"])]
        delta = XO.metrics_delta(tm, bm)
        matrix_rows.append({
            "base": d["base"], "added": d["added"], "removed": d["removed"],
            "added_name": identity.db_name(d["added"]),
            "removed_name": identity.db_name(d["removed"]),
            "delta": delta, "target": tm})
    marginal_rows = []
    for d in marginal_defs:
        refm = vals[(d["ref_key"], d["orig"])]
        tm = vals[(d["target"], d["orig"])]
        delta = XO.metrics_delta(tm, refm)
        marginal_rows.append({
            "base": d["base"], "focus": d["focus"], "label": d["label"],
            "step": d["step"], "released": d["released"],
            "released_name": identity.db_name(d["released"]),
            "release_slots": d["release_slots"],
            "delta": delta, "ref_metrics": refm, "target_metrics": tm})
    focus_summary = XO.summarize_focus(marginal_rows, metrics_keys)
    delta_keys = [f"delta_{k}" for k in metrics_keys]
    matrix_flat = []
    for r in matrix_rows:
        row = {k: r[k] for k in ("base", "added", "removed",
                                 "added_name", "removed_name")}
        row.update({f"delta_{k}": v for k, v in r["delta"].items()})
        matrix_flat.append(row)
    marginal_flat = []
    for r in marginal_rows:
        row = {k: r[k] for k in ("base", "focus", "label", "step", "released",
                                 "released_name")}
        row["release_slots"] = json.dumps(r["release_slots"], sort_keys=True)
        row.update({f"delta_{k}": v for k, v in r["delta"].items()})
        marginal_flat.append(row)
    XO.write_csv(out_dir / "exchange_matrix.csv", matrix_flat,
                 ["base", "added", "removed", "added_name", "removed_name"] +
                 delta_keys)
    XO.write_csv(out_dir / "focus_marginals.csv", marginal_flat,
                 ["base", "focus", "label", "step", "released",
                  "released_name", "release_slots"] + delta_keys)
    summary = {
        "schema": "r10_exchange_v1",
        "base_decks": names,
        "universe": universe,
        "focus_cards": [{"code": c, "label": l,
                         "name": identity.db_name(c)}
                        for c, l in XC.FOCUS],
        "metric_keys": metrics_keys,
        "base_metrics": base_metrics,
        "focus_summary": focus_summary,
        "focus_marginals": marginal_rows,
        "matrix_rows_count": len(matrix_rows),
        "marginal_rows_count": len(marginal_rows),
        "unique_decks_evaluated": len(task_list),
        "processes": procs,
        "elapsed_sec": round(time.perf_counter() - t0, 3),
        "eval_sec": round(eval_sec, 3),
    }
    path = out_dir / "exchange.json"
    path.write_text(json.dumps(summary, ensure_ascii=False, indent=1),
                    encoding="utf-8")
    return summary, path


if __name__ == "__main__":
    r, p = run()
    print(json.dumps({"path": str(p), "unique": r["unique_decks_evaluated"],
                      "matrix": r["matrix_rows_count"],
                      "marginal": r["marginal_rows_count"],
                      "elapsed": r["elapsed_sec"]}))
