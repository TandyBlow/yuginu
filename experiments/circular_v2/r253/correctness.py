"""Correctness orchestration: oracle, edges, YDK order, workers, grids."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor

from . import deck as D
from . import paths as P
from . import prob as PR
from . import tactic as T
from .correctness_cases import (edge_checks, oracle_checks,
                                synthetic_tactics)


def _worker_target(args):
    vec, ts = args
    r = PR.evaluate(Counter(vec), Counter({D.TARGET: 1}), ts)
    return r["numerator"], r["denominator"]


def ydk_and_worker():
    deck = D.build_deck({D.CANDIDATES_5[0]: 2, D.EQUATION: 1},
                        {D.MAGE: 1})
    main = list(deck["main"])
    extra = list(deck["extra"])
    a = P.write_ydk("_tmp_order_a.ydk", main, extra)
    b = P.write_ydk("_tmp_order_b.ydk", list(reversed(main)),
                    list(reversed(extra)))
    ra, rb = P.read_ydk(a["path"]), P.read_ydk(b["path"])
    same = (Counter(ra["main"]) == Counter(rb["main"]) and
            Counter(ra["extra"]) == Counter(rb["extra"]))
    for k in ("a", "b"):
        (P.ensure() / f"_tmp_order_{k}.ydk").unlink(missing_ok=True)
    ts = synthetic_tactics()
    vecs = [{36521307: 2, 16360142: 1, 17946349: 1, 27182739: 1,
             14025912: 1, 126218: 6},
            {36521307: 1, 16360142: 1, 17946349: 1, 27182739: 2, 126218: 7},
            {36521307: 3, 16360142: 2, 17946349: 2, 27182739: 2, 126218: 3},
            {36521307: 1, 16360142: 0, 17946349: 0, 27182739: 0, 126218: 11}]
    seq = [_worker_target((v, ts)) for v in vecs]
    try:
        with ProcessPoolExecutor(max_workers=2) as ex:
            par = list(ex.map(_worker_target, [(v, ts) for v in vecs]))
        worker = {"worker_count": 2, "match": seq == par, "seq": seq,
                  "par": par}
    except Exception as e:
        worker = {"error": repr(e)}
    return {"ydk_order_invariant": same, "worker": worker}


def grid_checks():
    out = {}
    try:
        g5 = P.read_json(P.ensure() / "grid5.json")
        xs = sorted({tuple(r[f"x{i}"] for i in range(5)) for r in g5["rows"]})
        out["grid5"] = {"rows": len(g5["rows"]), "x_configs": len(xs),
                        "expected_x": 1024, "ok": (len(g5["rows"]) == 16384
                                                   and len(xs) == 1024)}
    except Exception as e:
        out["grid5"] = {"error": repr(e)}
    try:
        g6 = P.read_json(P.ensure() / "grid6.json")
        xs = sorted({tuple(r[f"x{i}"] for i in range(6))
                     for r in g6["rows"]})
        out["grid6"] = {"rows": len(g6["rows"]), "x_configs": len(xs),
                        "expected_x": 4096, "ok": (len(g6["rows"]) == 65536
                                                   and len(xs) == 4096)}
    except Exception as e:
        out["grid6"] = {"error": repr(e)}
    csv_a = P.ensure() / "exp_a_configs.csv"
    out["exp_a_csv_rows"] = (sum(1 for _ in csv_a.open(encoding="utf8"))
                             - 1) if csv_a.exists() else None
    csv_e = P.ensure() / "exp_e_configs_4096.csv"
    out["exp_e_4096_csv_rows"] = (sum(1 for _ in csv_e.open(encoding="utf8"))
                                  - 1) if csv_e.exists() else None
    return out


def run(save=True):
    res = {"schema": "r253_correctness_v1", "oracle": oracle_checks(),
           "edges": edge_checks(), "ydk_worker": ydk_and_worker(),
           "grids": grid_checks()}
    res["all_ok"] = (res["oracle"]["all_agree"] and
                     res["edges"]["extra_none_status"] == T.UNKNOWN and
                     res["edges"]["extra_empty_status"] == T.VIOLATED and
                     res["edges"]["normal_ok_status"] == T.SATISFIED and
                     res["edges"]["exhausted_status"] == T.VIOLATED and
                     res["edges"]["deck41_weight_ok"] and
                     res["edges"]["zero_copy_num"] == 0 and
                     res["edges"]["dup_t5_status"] == T.SATISFIED and
                     res["edges"]["support_missing_plan"] == 0 and
                     res["edges"]["support_missing_pattern"] > 0 and
                     res["edges"]["overlap_generic_specific"] > 0 and
                     res["edges"]["dup_t5_only_num"] == 120 and
                     not res["edges"]["db_unverified"] and
                     res["ydk_worker"]["ydk_order_invariant"])
    if save:
        P.write_json("results_correctness.json", res)
    return res


def main():
    r = run()
    print("oracle agree", r["oracle"]["all_agree"], [
        (x["oracle"], x["prob"], x["sweep"], x["denominator"])
        for x in r["oracle"]["rows"]])
    print("edges", {k: v for k, v in r["edges"].items() if k != "db_unverified"})
    print("ydk_worker", r["ydk_worker"])
    print("grids", r["grids"])
    print("all_ok", r["all_ok"])


if __name__ == "__main__":
    main()
