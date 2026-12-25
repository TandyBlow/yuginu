"""Experiment C: marginal value, copy deltas and pairwise interactions."""
from . import paths as P
from .exp_c_inter import interactions

NAMES = [f"x{i}" for i in range(5)] + ["s_eq", "s_m"]
DEN = 658008
BUDGETS = [5, 8, 10, 12, 15, 18, 20]


def _key(r):
    return (int(r["x0"]), int(r["x1"]), int(r["x2"]), int(r["x3"]),
            int(r["x4"]), int(r["s_eq"]), int(r["s_m"]))


def _build(grid):
    tbl = {}
    for r in grid["rows"]:
        k = _key(r)
        tbl[k] = {"num": int(r["numerator"]),
                  "slots": int(r["slots"]),
                  "p": float(r["probability"])}
    return tbl


def _get(tbl, cfg, i, v):
    c = list(cfg)
    c[i] = v
    return tbl.get(tuple(c))


def var_budget(tbl):
    rows = []
    for B in BUDGETS:
        for i in range(7):
            by_k = {}
            for k in range(4):
                best = None
                for key, row in tbl.items():
                    if key[i] != k or row["slots"] > B:
                        continue
                    if best is None or row["num"] > best["num"]:
                        best = {"num": row["num"], "slots": row["slots"],
                                "cfg": list(key)}
                by_k[k] = best
            for k in range(4):
                cur, prev = by_k[k], by_k.get(k - 1)
                rows.append({
                    "budget": B, "var": NAMES[i], "k": k,
                    "feasible": cur is not None,
                    "v_num": cur["num"] if cur else None,
                    "v_prob": cur["num"] / DEN if cur else None,
                    "best_cfg": cur["cfg"] if cur else None,
                    "best_slots": cur["slots"] if cur else None,
                    "delta_num": (cur["num"] - prev["num"]
                                  if cur and prev else None),
                    "delta_prob": ((cur["num"] - prev["num"]) / DEN
                                   if cur and prev else None)})
    return rows


def local_deltas(tbl, cfg, label):
    rows = []
    for i in range(7):
        vals = {k: _get(tbl, cfg, i, k) for k in range(4)}
        for k in range(4):
            cur, prev = vals[k], vals.get(k - 1)
            rows.append({
                "ref": label, "cfg": list(cfg), "var": NAMES[i], "k": k,
                "feasible": cur is not None,
                "num": cur["num"] if cur else None,
                "p": cur["num"] / DEN if cur else None,
                "slots": cur["slots"] if cur else None,
                "delta_num": (cur["num"] - prev["num"]
                              if cur and prev else None),
                "delta_prob": ((cur["num"] - prev["num"]) / DEN
                               if cur and prev else None)})
    return rows


def analyze(grid, save=True):
    tbl = _build(grid)
    vb = var_budget(tbl)
    refs = {"ref_mid_12": (2, 2, 2, 2, 2, 1, 1),
            "ref_best_le12": (3, 1, 2, 2, 3, 1, 0),
            "ref_all3": (3, 3, 3, 3, 3, 3, 3)}
    ld = []
    for label, cfg in refs.items():
        ld.extend(local_deltas(tbl, cfg, label))
    inter = interactions(tbl, NAMES, DEN)
    summary = {
        "schema": "r253_exp_c_v1", "db_version": grid["meta"]["db_version"],
        "definitions": {
            "V_i(k,B)": "max numerator with var i = k, total slots <= B",
            "delta_i(k,B)": "V_i(k,B) - V_i(k-1,B)", "vars": NAMES,
            "interaction_local_mid": ("F(+,+)-F(+,-)-F(-,+)+F(-,-) at "
                                      "fixed others mid=(2,2,2,2,2,1,1); "
                                      "slots vary 8..16"),
            "interaction_budget": ("max-over-others at fixed corners "
                                   "(i,j) in {(3,3),(3,1),(1,3),(1,1)} "
                                   "with total slots <= B"),
            "denominator": DEN},
        "var_budget_rows": vb, "local_delta_rows": ld,
        "interactions": inter,
        "interaction_count_feasible": sum(1 for r in inter if r["feasible"]),
        "interaction_count_infeasible": sum(1 for r in inter
                                            if not r["feasible"]),
        "negative_local_deltas": [r for r in ld
                                  if r["delta_num"] is not None and
                                  r["delta_num"] < 0],
        "negative_budget_deltas": [r for r in vb
                                   if r["delta_num"] is not None and
                                   r["delta_num"] < 0]}
    if save:
        csv1 = [{k: r[k] for k in ("budget", "var", "k", "feasible",
                                   "v_num", "v_prob", "delta_num",
                                   "delta_prob", "best_slots")}
                for r in vb]
        P.write_csv("exp_c_v.csv", csv1, list(csv1[0].keys()))
        csv2 = [{k: r[k] for k in ("ref", "var", "k", "feasible",
                                   "num", "p", "delta_num", "delta_prob",
                                   "slots")} for r in ld]
        P.write_csv("exp_c_local.csv", csv2, list(csv2[0].keys()))
        csv3 = []
        for r in inter:
            if not r["feasible"]:
                continue
            csv3.append({
                "mode": r["mode"], "pair": ",".join(r["pair"]),
                "I_num": r["I_num"], "I_prob": r["I_prob"],
                **{k: r.get(k) for k in ("Fpp", "Fpm", "Fmp", "Fmm")},
                **{f"v_{k}": v for k, v in (r.get("vals") or {}).items()}})
        if csv3:
            P.write_csv("exp_c_interactions.csv", csv3,
                        list(csv3[0].keys()))
        P.write_json("results_exp_c.json", summary)
    return summary


def main():
    grid = P.read_json(P.ensure() / "grid5.json")
    out = analyze(grid)
    print("feasible interactions", out["interaction_count_feasible"],
          "infeasible", out["interaction_count_infeasible"])
    print("negative local deltas", len(out["negative_local_deltas"]),
          "negative budget deltas", len(out["negative_budget_deltas"]))
    print("budget var deltas B=12:")
    for r in out["var_budget_rows"]:
        if r["budget"] == 12:
            print(r["var"], "k=", r["k"], "V=", r["v_prob"],
                  "d=", r["delta_prob"])
    print("budget interactions B=12:")
    for r in out["interactions"]:
        if r["mode"] == "budget_12":
            print(r["pair"], r["feasible"], r.get("I_prob"))


if __name__ == "__main__":
    main()
