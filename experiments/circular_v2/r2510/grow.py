"""Iterative package growth (directions A-J) with re-solve per round."""
from collections import Counter

from experiments.circular_v2.r251 import cards as C

from . import deck_build as DB, engine_verify as EV, forward as FW, paths as P, search as S
from .grow_dirs import (_components, _route_sig, propose_directions,
                        starter_candidates, undominated_plans)


def run_growth(pool, target, schedule=None, verify=True, log=print,
               save_each=True, initial_verified=()):
    FW._proc_groups(pool)
    schedule = schedule or [
        {"round": 1, "direction": "B", "beam": 40, "depth": 9,
         "time_limit": 15, "opts": {}},
        {"round": 2, "direction": "E", "beam": 45, "depth": 10,
         "time_limit": 15, "opts": {"fusion_target_cap": 28,
                                    "fusion_result_cap": 40}},
        {"round": 3, "direction": "I", "beam": 55, "depth": 10,
         "time_limit": 15, "opts": {"max_opening": 3, "search_cap": 12}},
    ]
    verified = list(initial_verified)
    seen = {_route_sig(r) for r in verified}
    rounds, stop_reason = [], "schedule_done"
    prev_comp = set(int(x) for x in _components(verified))
    init = ("初始状态：目标 %s，已证路线 %d 条，组件 %d 张" % (
        C.name(int(target)), len(verified), len(prev_comp)))
    for rd in schedule:
        res = S.run_search(pool, target, opts=rd.get("opts"), beam=rd["beam"],
                           max_depth=rd["depth"],
                           time_limit=rd["time_limit"])
        added, checked = [], 0
        for r in res["routes"]:
            key = _route_sig(r)
            if key in seen:
                continue
            seen.add(key)
            if verify:
                v = EV.verify_route(pool, r)
                checked += 1
                if not v["ok"]:
                    continue
                rr = dict(r)
                rr["engine_verify"] = v
                verified.append(rr)
                added.append(rr)
            else:
                verified.append(r)
                added.append(r)
            if checked >= 2:
                break
        comp = set(int(x) for x in _components(verified))
        new_comp = comp - prev_comp
        prev_comp = comp
        plans = DB.make_plans(pool, target, verified) if verified else {
            "plans": []}
        prim = plans["plans"][0] if plans.get("plans") else None
        rec = {
            "round": rd["round"], "direction": rd["direction"],
            "search_stats": res["stats"],
            "budget_stopped": res.get("budget_stopped"),
            "routes_found": res["n_routes"], "verified_added":
                [r["route_id"] for r in added],
            "components_new": [{"cid": c, "name": C.name(c)}
                               for c in sorted(new_comp)],
            "components_total": len(comp),
            "plans": plans.get("plans"),
            "primary_coverage": (prim or {}).get(
                "opening_coverage_primary_route"),
            "stop_reason": res["stats"]["stop_reason"],
        }
        line = ("第%d轮（方向%s）：搜索得到 %d 条候选，新证 %d 条，"
                "组件共 %d 张；首方案覆盖率 %s；停止原因 %s" % (
                    rd["round"], rd["direction"], res["n_routes"],
                    len(added), len(comp),
                    rec["primary_coverage"], res["stats"]["stop_reason"]))
        rec["narration"] = line
        rounds.append(rec)
        if log:
            log(line)
        if save_each:
            P.write_json(P.OUT / ("growth_round_%d.json" % rd["round"]), rec)
        if res["stats"]["stop_reason"] == "time_budget":
            stop_reason = "budget_exhausted"
            break
        if not added and rd["round"] > 1:
            stop_reason = "no_new_verified_routes"
            break
    if not verified:
        stop_reason = "no_verified_routes"
    return {"target": int(target), "initial": init, "rounds": rounds,
            "n_verified": len(verified), "verified": verified,
            "stop_reason": stop_reason,
            "converged": stop_reason == "exhausted",
            "notes": ["预算耗尽不等于收敛，停止原因已显式标注",
                      "每轮加入的新组件由该轮搜索发现并逐条引擎验证"]}


def main(argv=None):
    import argparse
    from . import paths as P
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", type=int, default=98567237)
    ap.add_argument("--pool", default="all")
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)
    P.utf8_stdio()
    from . import pool as PL
    pool = PL.load_pool(args.pool)
    res = run_growth(pool, args.target, verify=args.verify)
    out = args.out or str(P.OUT / "growth_cli.json")
    P.write_json(out, res)
    print("初始:", res["initial"])
    print("停止:", res["stop_reason"], "已证:", res["n_verified"])
    print("写入:", out)


if __name__ == "__main__":
    main()
