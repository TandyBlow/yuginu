"""Experiment A: 1024 exact copy vectors under fixed vs full-cost supports."""
from collections import Counter, defaultdict

from . import common as CM
from . import deck as D
from . import paths as P

XKEYS = ["x0", "x1", "x2", "x3", "x4"]


def xt(r):
    return tuple(int(r[k]) for k in XKEYS)


def analyze(grid, save=True):
    rows = grid["rows"]
    meta = grid["meta"]
    a1 = {}
    by_x = defaultdict(list)
    for r in rows:
        x = xt(r)
        by_x[x].append(r)
        if int(r["s_eq"]) == 1 and int(r["s_m"]) == 1:
            a1[x] = r
    a2 = {}
    a2_ties = {}
    for x, rs in by_x.items():
        best = max(rs, key=lambda r: (r["probability"], -r["slots"]))
        ties = [r for r in rs if r["probability"] == best["probability"]]
        best_min = min(ties, key=lambda r: (r["slots"], r["s_eq"], r["s_m"]))
        a2[x] = best_min
        a2_ties[x] = len({(r["s_eq"], r["s_m"], r["slots"]) for r in ties})
    out_rows = []
    for x in sorted(a1):
        r1, r2 = a1[x], a2[x]
        xd = CM.x_dict(x)
        out_rows.append({
            **{f"x{i}": x[i] for i in range(5)},
            "slots_a1": r1["slots"], "num_a1": r1["numerator"],
            "p_a1": r1["probability"], "pat_a1": r1["pattern_probability"],
            "a1_deck_missing": r1["deck_missing_weight"],
            "a2_s_eq": r2["s_eq"], "a2_s_m": r2["s_m"],
            "slots_a2": r2["slots"], "num_a2": r2["numerator"],
            "p_a2": r2["probability"], "pat_a2": r2["pattern_probability"],
            "a2_deck_missing": r2["deck_missing_weight"],
            "a2_support_ties": a2_ties[x],
            "a1_cards": D.spec_text(xd, {D.EQUATION: 1, D.MAGE: 1}),
            "a2_cards": D.spec_text(xd, {D.EQUATION: r2["s_eq"],
                                          D.MAGE: r2["s_m"]}),
        })
    mono = {}
    for label, table in (("a1", a1), ("a2", a2)):
        dec, eq, inc = [], 0, 0
        for x in table:
            for i in range(5):
                if x[i] >= 3:
                    continue
                y = list(x)
                y[i] += 1
                y = tuple(y)
                if y not in table:
                    continue
                d = table[y]["numerator"] - table[x]["numerator"]
                if d < 0:
                    dec.append({"from": x, "to": y, "card": i,
                                "delta_num": d})
                elif d == 0:
                    eq += 1
                else:
                    inc += 1
        mono[label] = {"decrease": len(dec), "equal": eq,
                       "increase": inc, "examples": dec[:12]}
    top = sorted(out_rows, key=lambda r: -r["p_a2"])[:15]
    top_eff = sorted(out_rows, key=lambda r: (-(r["p_a2"] /
                                               max(1, r["slots_a2"]))))[:10]
    sup_dist = Counter((r["a2_s_eq"], r["a2_s_m"]) for r in out_rows)
    summary = {
        "schema": "r253_exp_a_v1", "db_version": meta["db_version"],
        "n_configs": len(out_rows), "grid_rows": len(rows),
        "grid_wall_s": meta.get("wall_s"),
        "assumptions": {
            "copy_limit": 3, "support_pool": [D.EQUATION, D.MAGE],
            "a1_fixed_supports": {str(D.EQUATION): 1, str(D.MAGE): 1},
            "a1_fixed_support_slots": 2,
            "a2_rule": "best over supports 0..3, tie-break fewest slots",
            "hand_size": 5, "denominator": 658008,
        },
        "best_a1": max(out_rows, key=lambda r: r["p_a1"]),
        "best_a2": max(out_rows, key=lambda r: r["p_a2"]),
        "top_a2": top,
        "top_a2_per_slot": top_eff,
        "a2_support_distribution": {f"{k[0]},{k[1]}": v
                                     for k, v in sorted(sup_dist.items())},
        "a2_omits_support_configs": sum(
            1 for r in out_rows if r["a2_s_eq"] == 0 or r["a2_s_m"] == 0),
        "monotonicity": mono,
        "pattern_gap_a2_max": max(r["pat_a2"] - r["p_a2"] for r in out_rows),
        "mean_p_a1": sum(r["p_a1"] for r in out_rows) / len(out_rows),
        "mean_p_a2": sum(r["p_a2"] for r in out_rows) / len(out_rows),
        "a2_ties_multi": sum(1 for r in out_rows if r["a2_support_ties"] > 1),
        "rows": out_rows,
    }
    if save:
        P.write_csv("exp_a_configs.csv", out_rows,
                    list(out_rows[0].keys()))
        P.write_json("results_exp_a.json", summary)
    return summary


def main():
    db = CM.load_db()
    gp = P.ensure() / "grid5.json"
    if gp.exists():
        grid = P.read_json(gp)
    else:
        grid = __import__(
            "experiments.circular_v2.r253.grid",
            fromlist=["build_grid"]).build_grid(db, save="grid5")
    out = analyze(grid)
    print({k: out[k] for k in ("n_configs", "best_a1", "best_a2",
                               "a2_omits_support_configs",
                               "a2_ties_multi")})
    print("mono", {k: {x: v[x] for x in ("decrease", "equal", "increase")}
                   for k, v in out["monotonicity"].items()})


if __name__ == "__main__":
    main()
