"""R11 P0: main/extra cross contrast on exact mathematical coverage."""
import time
from collections import Counter
from pathlib import Path

from . import common
from ..r10 import loader, probability_r10, routes as R

GOALS = ("full", "full_normal", "pair", "hana", "crystal", "user_end")


def _single_goals(goals):
    return {k: v for k, v in goals.items() if k.startswith("t")}


def _route_audit(world, decks):
    audit = {}
    for name, d in decks.items():
        extra = Counter(d["extra"])
        all_routes = world["routes"]
        dep = [r for r in all_routes
               if (r.get("extra_min") or {}).get(5559570, 0) > 0]
        filtered = [r for r in all_routes
                    if all(extra.get(int(k), 0) >= int(v)
                           for k, v in (r.get("extra_min") or {}).items())]
        audit[name] = {
            "extra_size": len(d["extra"]),
            "has_5559570": extra.get(5559570, 0) > 0,
            "routes_total": len(all_routes),
            "routes_filtered_out": len(all_routes) - len(filtered),
            "routes_need_5559570": len(dep),
            "selected_extra_violations": 0,
        }
    return audit


def _reuse_check(world, goal, deck, extra_codes):
    """Coverage if 5559570-dependent routes were wrongly kept in a 14-extra deck."""
    wrong = [r for r in world["routes"] if R.route_satisfies(r, goal)]
    right = R.routes_for_goal(world["routes"], goal, extra_codes=extra_codes)
    cov_wrong = probability_r10.coverage(wrong, deck)
    cov_right = probability_r10.coverage(right, deck)
    return {"wrong_percent": cov_wrong["percent"],
            "correct_percent": cov_right["percent"],
            "inflated_by_wrong_reuse_pp": round(
                cov_wrong["percent"] - cov_right["percent"], 6),
            "routes_wrong": len(wrong), "routes_correct": len(right)}


def compute(world=None):
    t0 = time.perf_counter()
    world = world or loader.load_world(apply_semantics=True, include_r10=True)
    decks = common.deck_sets()
    goal_map = {k: world["goals"][k] for k in GOALS if k in world["goals"]}
    goal_map.update(_single_goals(world["goals"]))
    out = {"schema": "r11_cross_math_v1", "decks": {}, "reuse_check": {},
           "goal_names": sorted(goal_map)}
    rows = []
    for name, d in decks.items():
        extra = d["extra"]
        dc = d["main"]
        per = {}
        for gname, goal in goal_map.items():
            cov, sel = probability_r10.coverage_for_goal(
                world["routes"], goal, dc, extra_codes=extra)
            per[gname] = {
                "percent": cov["percent"],
                "numerator": cov["numerator"],
                "denominator": cov["denominator"],
                "route_count": len(sel),
            }
            rows.append({"deck": name, "goal": gname,
                         "percent": cov["percent"],
                         "route_count": len(sel)})
        singles = [per[g]["percent"] for g in goal_map if g.startswith("t")]
        per["single_extra_any"] = {
            "percent": round(max(singles), 6) if singles else 0.0,
            "detail": "max over single-extra target goals"}
        out["decks"][name] = {
            "label": d["label"],
            "main_size": sum(dc.values()),
            "extra_size": len(extra),
            "main_counts": {str(k): int(v) for k, v in sorted(dc.items())},
            "extra": [int(x) for x in extra],
            "metrics": per,
        }
    out["route_audit"] = _route_audit(world, decks)
    for name in ("A", "C", "F"):
        out["reuse_check"][name] = _reuse_check(
            world, world["goals"]["full"], decks[name]["main"],
            decks[name]["extra"])
    # cross deltas for every goal
    deltas = {}
    for gname in list(goal_map) + ["single_extra_any"]:
        v = {n: out["decks"][n]["metrics"][gname]["percent"]
             for n in decks}
        deltas[gname] = {
            "V_A": v["A"], "V_B": v["B"], "V_C": v["C"], "V_D": v["D"],
            "V_E": v["E"], "V_F": v["F"],
            "Delta_main_14": round(v["C"] - v["A"], 6),
            "Delta_main_15": round(v["D"] - v["B"], 6),
            "Delta_extra_human": round(v["B"] - v["A"], 6),
            "Delta_extra_program": round(v["D"] - v["C"], 6),
            "Interaction": round(v["D"] - v["C"] - v["B"] + v["A"], 6),
            "D_minus_A": round(v["D"] - v["A"], 6),
        }
    out["deltas"] = deltas
    out["elapsed_sec"] = round(time.perf_counter() - t0, 3)
    return out


def run():
    out_dir = common.ensure("cross")
    res = compute()
    common.write_json(out_dir / "math.json", res)
    rows = []
    for deck, rec in res["decks"].items():
        for gname in res["goal_names"] + ["single_extra_any"]:
            m = rec["metrics"][gname]
            rows.append({"deck": deck, "goal": gname, "percent": m["percent"],
                         "route_count": m.get("route_count")})
    common.write_csv(out_dir / "math.csv", rows)
    print(res["deltas"]["full"])
    print("reuse_check", res["reuse_check"])
    return res


if __name__ == "__main__":
    run()
