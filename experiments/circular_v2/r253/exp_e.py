"""Experiment E (part 1): 6-candidate exact, limits, bans, lflist."""
from . import common as CM
from . import deck as D
from . import paths as P
from .exp_e_limits import limits_bans, lflist_check
from .exp_e_util import best_le

B5 = [5, 8, 10, 12, 15, 16, 20, 99]


def six_cand(g5, g6, db):
    r5, r6 = g5["rows"], g6["rows"]
    out = {"budgets": {}, "addon_routes": {}}
    for B in B5:
        b5 = best_le(r5, B, nx=5)
        b6 = best_le(r6, B, nx=6)
        b6_no = best_le(r6, B, filt=lambda r: int(r["x5"]) == 0, nx=6)
        b6_with = best_le(r6, B, filt=lambda r: int(r["x5"]) > 0, nx=6)
        out["budgets"][str(B)] = {
            "best5": b5, "best6": b6, "best6_no_addon": b6_no,
            "best6_with_addon": b6_with,
            "delta_num": b6["numerator"] - b5["numerator"],
            "delta_prob": b6["probability"] - b5["probability"],
            "addon_selected": b6["cfg"][5] > 0,
            "no_addon_ties_at_best": sum(
                1 for r in r6 if int(r["slots"]) <= B and
                int(r["x5"]) == 0 and
                int(r["numerator"]) == b6["numerator"])}
    best6 = best_le(r6, 99, nx=6)
    out["best6_global"] = best6
    out["equally_good_without_addon_global"] = sum(
        1 for r in r6 if int(r["x5"]) == 0 and
        int(r["numerator"]) == best6["numerator"])
    sw = CM.get_sweep(db["tactics"], CM.CLASS6, db["version"])
    for label in ("12", "99"):
        cfg = out["budgets"][label]["best6"]["cfg"]
        xd = {c: cfg[i] for i, c in enumerate(D.CANDIDATES_5)}
        xd[D.ADDON] = cfg[5]
        sup = {D.EQUATION: cfg[6], D.MAGE: cfg[7]}
        vec = D.deck_class_vector(xd, sup, CM.CLASS6)
        ev = sw.evaluate(vec, per_tactic=True)
        addon_routes, other = [], []
        for i, pt in enumerate(ev["per_tactic"]):
            t = sw.tactics[i]
            named_addon = any(s.get("k") == "named" and
                              int(s.get("cid", -1)) == D.ADDON
                              for z in ("H", "D", "E")
                              for s in t.get(z) or [])
            row = {"id": t["id"], "covered": pt["covered_weight"],
                   "unique": pt["unique_weight"], "active": pt["active"]}
            (addon_routes if named_addon else other).append(row)
        out["addon_routes"][label] = {
            "cfg": cfg,
            "active_addon_tactics": sum(1 for r in addon_routes
                                        if r["active"]),
            "active_other_tactics": sum(1 for r in other if r["active"]),
            "addon_covered_weight": sum(r["covered"] for r in addon_routes),
            "addon_unique_weight": sum(r["unique"] for r in addon_routes),
            "total_numerator": ev["numerator"],
            "addon_routes": [r for r in addon_routes if r["active"]]}
    return out


def configs_4096(g6):
    from collections import defaultdict
    groups = defaultdict(list)
    for r in g6["rows"]:
        groups[tuple(int(r[f"x{i}"]) for i in range(6))].append(r)
    out = []
    for x, rs in sorted(groups.items()):
        mx = max(int(r["numerator"]) for r in rs)
        ties = [r for r in rs if int(r["numerator"]) == mx]
        rep = min(ties, key=lambda r: (int(r["slots"]), r["s_eq"],
                                       r["s_m"]))
        out.append({
            **{f"x{i}": x[i] for i in range(6)},
            "s_eq": rep["s_eq"], "s_m": rep["s_m"],
            "slots": rep["slots"], "numerator": mx,
            "denominator": rep["denominator"],
            "probability": mx / int(rep["denominator"]),
            "pattern_numerator": rep["pattern_numerator"],
            "pattern_probability": rep["pattern_probability"],
            "deck_missing_weight": rep["deck_missing_weight"],
            "support_ties": len({(r["s_eq"], r["s_m"], r["slots"])
                                 for r in ties})})
    return out


def run(save=True):
    g5 = P.read_json(P.ensure() / "grid5.json")
    g6 = P.read_json(P.ensure() / "grid6.json")
    db = CM.load_db()
    six = six_cand(g5, g6, db)
    cases, lim_rows = limits_bans(g5, g6)
    lf = lflist_check(g5)
    cfg4096 = configs_4096(g6)
    out = {"schema": "r253_exp_e_v1", "db_version": db["version"],
           "six_candidate": six, "limit_ban_cases": cases, "lflist": lf,
           "n_configs_4096": len(cfg4096)}
    if save:
        P.write_csv("exp_e_limits.csv", lim_rows,
                    list(lim_rows[0].keys()))
        P.write_csv("exp_e_configs_4096.csv", cfg4096,
                    list(cfg4096[0].keys()))
        P.write_json("results_exp_e.json", out)
    return out


def main():
    out = run()
    sc = out["six_candidate"]
    for B in ("8", "12", "16", "20", "99"):
        x = sc["budgets"][B]
        print(B, "p5", round(x["best5"]["probability"], 5),
              "p6", round(x["best6"]["probability"], 5),
              "addon", x["addon_selected"], "delta",
              round(x["delta_prob"], 5), "no_ties",
              x["no_addon_ties_at_best"])
    for k, v in sc["addon_routes"].items():
        print("routes", k, {kk: v[kk] for kk in (
            "active_addon_tactics", "active_other_tactics",
            "addon_covered_weight", "addon_unique_weight",
            "total_numerator")})
    for c in out["limit_ban_cases"]:
        if c["budget"] in (12, 99):
            print(c["experiment"], c["budget"], c["best"]["numerator"],
                  round(c["best"]["probability"], 5), c["best"]["cfg"])
    print("lflist", out["lflist"]["lflist"]["pool"])
    for c in out["lflist"]["cases"]:
        print("lflist", c["budget"], c["best"]["numerator"],
              round(c["best"]["probability"], 5), c["best"]["cfg"])


if __name__ == "__main__":
    main()
