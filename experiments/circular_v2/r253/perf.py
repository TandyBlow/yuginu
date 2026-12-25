"""Performance and cache-correctness measurements for R25.3."""
import time
from collections import Counter
from statistics import median

import psutil

from . import common as CM
from . import deck as D
from . import discover as DI
from . import grid as GR
from . import paths as P
from . import sweep as SW
from . import tactic as T


def _med(fn, n=100):
    ts = []
    for _ in range(n):
        t0 = time.perf_counter()
        fn()
        ts.append(time.perf_counter() - t0)
    return {"median_ms": round(median(ts) * 1000, 4),
            "mean_ms": round(sum(ts) / len(ts) * 1000, 4), "n": n}


def run(save=True):
    out = {"schema": "r253_perf_v1"}
    t0 = time.perf_counter()
    db = CM.load_db()
    out["load_db_s"] = round(time.perf_counter() - t0, 3)
    t0 = time.perf_counter()
    sw = SW.Sweep(db["tactics"], CM.CLASS5, extra_c={D.TARGET: 1})
    out["sweep_init_class5_s"] = round(time.perf_counter() - t0, 4)
    cfg_a = [3, 1, 2, 2, 3, 1, 0, 28]
    cfg_b = [2, 3, 0, 0, 3, 0, 0, 32]
    cfg_c = [2, 1, 2, 2, 3, 1, 0, 29]
    t0 = time.perf_counter()
    ra = sw.evaluate(cfg_a)
    out["single_eval_cold_ms"] = round((time.perf_counter() - t0) * 1000, 4)
    out["single_eval_warm"] = _med(lambda: sw.evaluate(cfg_a), 200)
    out["one_card_change"] = {
        "cfg_a": cfg_a, "cfg_c": cfg_c,
        "time_ms": _med(lambda: sw.evaluate(cfg_c), 200)["median_ms"],
        "num_a": ra["numerator"], "num_c": sw.evaluate(cfg_c)["numerator"],
        "a_ne_c": sw.evaluate(cfg_a)["numerator"] !=
        sw.evaluate(cfg_c)["numerator"]}
    g5 = P.read_json(P.ensure() / "grid5.json")
    g6 = P.read_json(P.ensure() / "grid6.json")
    out["grid5_wall_s"] = g5["meta"].get("wall_s")
    out["grid6_wall_s"] = g6["meta"].get("wall_s")
    out["grid5_rows"] = g5["meta"].get("n_rows")
    out["grid6_rows"] = g6["meta"].get("n_rows")
    # cache correctness across count changes and db versions
    sw_a = CM.get_sweep(db["tactics"], CM.CLASS5, db["version"])
    sw_b = CM.get_sweep(db["tactics"], CM.CLASS5, db["version"])
    sw3 = CM.get_sweep(db["tactics"], CM.CLASS5, db["version"] + "_x")
    out["cache"] = {
        "same_object": sw_a is sw_b,
        "version_key_new_object": sw3 is not sw_a,
        "count_change_reeval_ok":
        sw_a.evaluate(cfg_a)["numerator"] == ra["numerator"] and
        sw_a.evaluate(cfg_b)["numerator"] != ra["numerator"]}
    cnt = Counter(int(c) for c in D.load_base_deck()["main"])
    ex = Counter(int(c) for c in D.load_base_deck()["extra"])
    hand = [36521307, 16360142, 126218, 212652, 259314]
    t = db["tactics"][0]
    out["hand_condition"] = _med(
        lambda: T.feasible(t, cnt, hand, extra=ex), 500)
    # memory delta while building the 5-candidate grid
    proc = psutil.Process()
    rss0 = proc.memory_info().rss
    t0 = time.perf_counter()
    gr = GR.build_grid(db, with_addon=False, save=None)
    rss1 = proc.memory_info().rss
    out["grid5_build_repeat"] = {
        "wall_s": round(time.perf_counter() - t0, 2),
        "rows": len(gr["rows"]),
        "rss_before_mb": round(rss0 / 1048576, 2),
        "rss_after_mb": round(rss1 / 1048576, 2),
        "rss_delta_mb": round((rss1 - rss0) / 1048576, 2)}
    # engine verification timing (one tactic on base deck)
    deck = D.build_deck({D.CANDIDATES_5[0]: 3, D.CANDIDATES_5[1]: 1,
                         D.CANDIDATES_5[2]: 2, D.CANDIDATES_5[3]: 2,
                         D.CANDIDATES_5[4]: 3},
                        {D.EQUATION: 1})
    goal = {"target": D.TARGET, "goal_level": "G3",
            "granted_by": D.GRANT, "material_card": D.GRANT}
    fills = list(deck["fillers"].elements())
    t1 = time.perf_counter()
    vr = DI.verify_tactic(db["tactics"][0], deck, goal, fills)
    out["engine_verify_one_s"] = round(time.perf_counter() - t1, 3)
    out["engine_verify_one_ok"] = bool(vr.get("ok"))
    # sweep scaling by class count
    scale = []
    allc = CM.CLASS5 + [52354896, 53577438, 80965043, 89743495, 209710,
                        645087, 4550066, 8567955, 9190563, 13090893,
                        13173832, 16020923, 16188701, 16312943, 16684346]
    for k in (8, 10, 13, 18, 23):
        cls = list(allc[:k])
        if D.FILLER_PROXY not in cls:
            cls[-1] = D.FILLER_PROXY
        t1 = time.perf_counter()
        sx = SW.Sweep(db["tactics"], cls, extra_c={D.TARGET: 1})
        ti = time.perf_counter() - t1
        vec = [1] * (k - 1) + [40 - (k - 1)]
        t1 = time.perf_counter()
        sx.evaluate(vec)
        te = time.perf_counter() - t1
        scale.append({"classes": k, "init_s": round(ti, 4),
                      "eval_ms": round(te * 1000, 4),
                      "multisets": len(sx.hands)})
    out["scaling"] = scale
    if save:
        P.write_json("results_perf.json", out)
    return out


def main():
    r = run()
    for k, v in r.items():
        print(k, v)


if __name__ == "__main__":
    main()
