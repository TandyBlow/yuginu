"""Build additional real endboards targeting named extra-deck cards."""
import json
import time

from ..r8 import core
from ..r8.goalcheck import snapshot_summary
from ..r8.semantics import SemanticSource
from ..r9 import solver
from . import common, endboards as EB, prefix_runner as PR, semantics_r11
from . import snapshot_r11 as S11

GOALS = {
    "hongguang_98506199": {"field": [98506199]},
    "xiaoche_37675907": {"field": [37675907]},
    "dianpao_33158448": {"field": [33158448]},
}


def run(seeds=range(900000, 900006), out_dir=None, max_exp=1800,
        time_limit=10.0):
    out_dir = out_dir or common.ensure("endboards")
    semantics_r11.apply()
    src = SemanticSource("raw_lua_only")
    decks = common.deck_sets()
    main_counts = decks["C"]["main"]
    extra = decks["D"]["extra"]
    recs, failures = [], []
    t0 = time.perf_counter()
    for seed in seeds:
        spec, _ = EB.make_duel_spec(main_counts, extra, seed, opp_deck="耀圣")
        facts = src.load_all(list(core.semantic_scope(spec)))
        for gname, goal in GOALS.items():
            if sum(1 for r in recs if r["generated_from"]["goal_name"] ==
                   gname) >= 2:
                continue
            row = solver.solve_goal(
                spec, goal, src, facts, declared_hand=spec["hand"],
                max_expansions=max_exp, time_limit=time_limit)
            if not row.get("engine_verified"):
                failures.append({"seed": seed, "goal": gname,
                                 "status": row["status"]})
                continue
            res = PR.build_opening_turn(spec, row["plan"]["steps"], goal,
                                        facts, corpus=src.corpus)
            snap = res["snap"]
            state = S11.full_state(snap)
            rec = {
                "schema": "r11_endboard_v1",
                "id": f"T{len(recs):03d}", "kind": "real_opening_endboard",
                "generated_from": {"seed": seed, "goal_name": gname,
                                   "goal": goal,
                                   "algorithm": "greedy/goal_count",
                                   "max_expansions": max_exp,
                                   "time_limit": time_limit},
                "initial_hand": [int(x) for x in spec["hand"]],
                "initial_deck_order": [int(x) for x in spec["deck"]],
                "initial_full_deck_order": ([int(x) for x in spec["hand"]] +
                                            [int(x) for x in spec["deck"]]),
                "initial_opp_hand": [int(x) for x in spec["opp_hand"]],
                "initial_opp_deck_order": [int(x) for x in spec["opp_deck"]],
                "initial_opp_extra": [int(x) for x in spec["opp_extra"]],
                "initial_extra": [int(x) for x in spec["extra"]],
                "initial_rules": spec.get("rules"),
                "opponent_meta": spec.get("_r11_opp_meta"),
                "plan_steps": row["plan"]["steps"],
                "actions": res["actions"],
                "action_count": len(res["actions"]),
                "trace": res.get("trace"), "end_status": res["end_status"],
                "failure": res.get("failure"), "state": state,
                "summary": snapshot_summary(snap, 0),
                "available_followups_at_opponent_main":
                    list((res.get("stop_prompt") or {}).get("choices") or ()),
                "features": EB._features(state),
                "restore": {"method": "prefix_replay",
                            "prefix_len": len(res["actions"])},
                "unsupported": state.get("unsupported"),
            }
            recs.append(rec)
    idx = {"schema": "r11_endboard_index_v1", "count": len(recs),
           "seeds": list(seeds), "opp_deck": "耀圣",
           "goals": list(GOALS), "records": [
               {"id": r["id"], "seed": r["generated_from"]["seed"],
                "goal": r["generated_from"]["goal_name"],
                "features": r["features"], "states": r["state"]}
               for r in recs], "failures": failures}
    common.write_json(out_dir / "endboards_T.json", idx)
    with (out_dir / "endboards_T.jsonl").open("w", encoding="utf-8") as f:
        for r in recs:
            f.write(json.dumps(r, ensure_ascii=False, default=str) + "\n")
    src.close()
    return idx, recs


if __name__ == "__main__":
    idx, recs = run()
    print(json.dumps({"count": idx["count"],
                      "goals": {g: sum(1 for r in recs if
                                       r["generated_from"]["goal_name"] == g)
                                for g in GOALS},
                      "failures": len(idx["failures"])},
                     ensure_ascii=False))
