"""Pairwise second-order interaction I(A,B) on fixed reference slots."""
import csv
import json
import multiprocessing as mp
import os
import time
from collections import Counter
from pathlib import Path

from ..r9 import deck_config
from . import exchange_core as XC, identity

OUT = Path(__file__).resolve().parent.parent / "r10_results" / "synergy"
REOPT = Path(__file__).resolve().parent.parent / "r10_results" / "reoptimize" / "decks.json"
REF_PAIRS = [(14558127, 14558127), (42141493, 70088809),
             (9742784, 97268402), (14558127, 42141493)]


def _load_bases():
    data = json.loads(REOPT.read_text(encoding="utf-8"))
    c = data["candidates"]
    names = [n for n in ("original", "program_r9", "corrected_consistency",
                         "expanded_full") if n in c]
    return names, {n: {int(k): int(v) for k, v in
                       c[n]["main_counts"].items()} for n in names}


def _swap_pair(deck, A, B, r1, r2):
    d = Counter(deck)
    if A == B or r1 == r2:
        if r1 == r2:
            if d.get(r1, 0) < 2:
                return None
            d[r1] -= 2
        else:
            if d.get(r1, 0) <= 0 or d.get(r2, 0) <= 0:
                return None
            d[r1] -= 1
            d[r2] -= 1
        if A == B:
            return None
    else:
        if d.get(r1, 0) <= 0 or d.get(r2, 0) <= 0:
            return None
        d[r1] -= 1
        d[r2] -= 1
    d = Counter({k: v for k, v in d.items() if v > 0})
    if d.get(A, 0) >= 3 or d.get(B, 0) >= 3:
        return None
    d[A] += 1
    d[B] += 1
    if d.get(A, 0) > 3 or d.get(B, 0) > 3:
        return None
    return {int(k): int(v) for k, v in sorted(d.items())}


def _swap_one(deck, add, r):
    d = Counter(deck)
    if d.get(r, 0) <= 0:
        return None
    d[r] -= 1
    if d[r] == 0:
        del d[r]
    if d.get(add, 0) >= 3:
        return None
    d[add] += 1
    return {int(k): int(v) for k, v in sorted(d.items())}


def _delta_i(v11, v10, v01, v00):
    out = {}
    for k in v00:
        if isinstance(v00[k], (int, float)) and all(
                isinstance(x.get(k), (int, float)) for x in (v11, v10, v01)):
            out[k] = round(float(v11[k]) - float(v10[k]) - float(v01[k]) +
                           float(v00[k]), 8)
    return out


def run(out_dir=None, processes=None):
    out_dir = Path(out_dir or OUT)
    out_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    names, bases = _load_bases()
    part = deck_config.partition()
    pool = [int(x) for x in part["variable_codes"]]
    tasks = set()
    base_keys = {n: XC.deck_key(bases[n]) for n in names}
    for n in names:
        tasks.add((base_keys[n], n == "original"))
    combos, defs = [], []
    for n in names:
        base = bases[n]
        orig = n == "original"
        for r1, r2 in REF_PAIRS:
            if r1 == r2 and base.get(r1, 0) < 2:
                continue
            if r1 != r2 and (base.get(r1, 0) <= 0 or base.get(r2, 0) <= 0):
                continue
            for i, A in enumerate(pool):
                for B in pool[i + 1:]:
                    d10 = _swap_one(base, A, r1)
                    d01 = _swap_one(base, B, r2)
                    d11 = _swap_pair(base, A, B, r1, r2)
                    affordable = bool(d10 and d01 and d11)
                    rec = {"base": n, "ref_pair": [r1, r2], "A": A, "B": B,
                           "A_name": identity.db_name(A),
                           "B_name": identity.db_name(B),
                           "affordable": affordable}
                    if not affordable:
                        combos.append(rec)
                        continue
                    k10, k01, k11 = (XC.deck_key(d10), XC.deck_key(d01),
                                     XC.deck_key(d11))
                    for k in (k10, k01, k11):
                        tasks.add((k, orig))
                    rec.update({"k10": k10, "k01": k01, "k11": k11,
                                "orig": orig})
                    defs.append(rec)
    task_list = sorted(tasks)
    procs = processes or min(6, os.cpu_count() or 4)
    t_eval = time.perf_counter()
    with mp.get_context("spawn").Pool(procs, initializer=XC.init_worker) as pool_mp:
        vals = dict(pool_mp.map(XC.eval_tuple, task_list, chunksize=4))
    eval_sec = time.perf_counter() - t_eval
    rows = []
    for rec in defs:
        v00 = vals[(base_keys[rec["base"]], rec["orig"])]
        v10 = vals[(rec["k10"], rec["orig"])]
        v01 = vals[(rec["k01"], rec["orig"])]
        v11 = vals[(rec["k11"], rec["orig"])]
        I = _delta_i(v11, v10, v01, v00)
        rows.append({k: rec[k] for k in ("base", "ref_pair", "A", "B",
                                         "A_name", "B_name")} | {
            "I": I,
            "V00_full": v00.get("full_cov"),
            "V10_full": v10.get("full_cov"),
            "V01_full": v01.get("full_cov"),
            "V11_full": v11.get("full_cov"),
        })
    metric_keys = sorted({k for r in rows for k in r["I"]})
    for r in rows:
        r["I_full_cov"] = r["I"].get("full_cov", 0.0)
        r["I_union"] = r["I"].get("tactic_union_cov", 0.0)
        r["I_pair"] = r["I"].get("pair_cov", 0.0)
    ranked = sorted(rows, key=lambda r: (r["I_full_cov"], r["I_union"]),
                    reverse=True)
    top_pos = ranked[:8]
    top_neg = list(reversed(ranked[-8:]))
    csv_rows = []
    for r in rows:
        row = {k: r[k] for k in ("base", "ref_pair", "A", "B", "A_name",
                                 "B_name", "I_full_cov", "I_union", "I_pair")}
        row["ref_pair"] = "-".join(str(x) for x in r["ref_pair"])
        row.update({f"I_{k}": v for k, v in r["I"].items()})
        csv_rows.append(row)
    fields = ["base", "ref_pair", "A", "B", "A_name", "B_name"] + \
        [f"I_{k}" for k in metric_keys]
    with (out_dir / "synergy_matrix.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for row in csv_rows:
            w.writerow({k: row.get(k) for k in fields})
    out = {
        "schema": "r10_synergy_v1",
        "base_decks": names,
        "variable_pool": pool,
        "reference_slot_pairs": REF_PAIRS,
        "affordable_combinations": len(rows),
        "unaffordable_combinations": len(combos) - len(rows),
        "metric_keys": metric_keys,
        "top_positive_full_interaction": top_pos,
        "top_negative_full_interaction": top_neg,
        "rows": rows,
        "unique_decks_evaluated": len(task_list),
        "processes": procs,
        "eval_sec": round(eval_sec, 3),
        "elapsed_sec": round(time.perf_counter() - t0, 3),
    }
    path = out_dir / "synergy.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                    encoding="utf-8")
    return out, path


if __name__ == "__main__":
    r, p = run()
    print(json.dumps({"path": str(p), "affordable": r["affordable_combinations"],
                      "unique": r["unique_decks_evaluated"],
                      "elapsed": r["elapsed_sec"]}))
