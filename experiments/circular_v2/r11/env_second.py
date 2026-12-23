"""P0-D environment: we go second facing a real opponent endboard."""
import json
import time

from ..r8.semantics import SemanticSource
from ..r9 import solver
from ..r10 import routes as R
from . import common, endboards as EB, interference as IF, policies as POL
from . import prefix_runner as PR, semantics_r11, snapshot_r11 as S11
from . import suppression as SUP


def _execute(live, prefix, plan, goal, facts, src, policy=None):
    return SUP.execute(live, prefix, plan, goal, facts, src,
                       active_player=1, policy=policy, stop_on_goal=True)


def run(seeds=(900000, 900001, 900002), out_dir=None,
        board_goal="hana", our_goal="math_laplace", max_exp=1500,
        time_limit=8.0):
    out_dir = out_dir or common.ensure("environments")
    semantics_r11.apply()
    src = SemanticSource("raw_lua_only")
    decks = common.deck_sets()
    board_main = decks["C"]["main"]
    board_extra = decks["D"]["extra"]
    t0 = time.perf_counter()
    rows = []
    for seed in seeds:
        live, _od = EB.make_duel_spec(
            board_main, board_extra, seed, opp_deck="斩机", opp_hand_n=6)
        facts = SUP._facts_for(src, list(live["hand"]) + list(live["deck"]) +
                               list(live["extra"]) + list(live["opp_hand"]) +
                               list(live["opp_deck"]) + list(live["opp_extra"]))
        board_spec = {"name": "board", "seed": seed, "hand": live["hand"],
                      "deck": live["deck"], "extra": live["extra"],
                      "opp_hand": [], "opp_deck": [], "opp_extra": [],
                      "opp_mzone": [], "opp_szone": [], "opp_policy":
                      {"mode": "passive"}, "forbidden": set(),
                      "forbidden_action_only": False, "turn_limit": 2,
                      "self_player": 0, "first_player": 0, "rules": {}}
        bg = R.target_goals(include_user=True)[board_goal]
        b_row = solver.solve_goal(board_spec, bg, src, facts,
                                  declared_hand=board_spec["hand"],
                                  max_expansions=max_exp, time_limit=time_limit)
        rec = {"seed": seed, "board_goal": board_goal,
               "board_status": b_row["status"],
               "board_plan_len": len((b_row.get("plan") or {}).get("steps")
                                     or ())}
        if not b_row.get("engine_verified"):
            rows.append(rec)
            continue
        pre = PR.build_opening_turn(live, b_row["plan"]["steps"], bg, facts,
                                    corpus=src.corpus)
        rec["board_actions"] = len(pre["actions"])
        rec["board_field"] = [int(c["code"]) for c in
                              pre["snap"]["zones"]["0"]["mzone"]]
        our_spec = {"name": "second", "seed": seed,
                    "hand": live["opp_hand"], "deck": live["opp_deck"],
                    "extra": live["opp_extra"], "opp_hand": [],
                    "opp_deck": [], "opp_extra": [], "opp_mzone": [],
                    "opp_szone": [], "opp_policy": {"mode": "passive"},
                    "forbidden": set(), "forbidden_action_only": False,
                    "turn_limit": 2, "self_player": 0, "first_player": 0,
                    "rules": {}}
        og = SUP.GOALS[our_goal]
        o_row = solver.solve_goal(our_spec, og, src, facts,
                                  declared_hand=our_spec["hand"],
                                  max_expansions=max_exp, time_limit=time_limit)
        rec["our_status"] = o_row["status"]
        rec["our_hand"] = live["opp_hand"]
        rec["our_plan_len"] = len((o_row.get("plan") or {}).get("steps") or ())
        if not o_row.get("engine_verified"):
            rows.append(rec)
            continue
        plan = o_row["plan"]["steps"]
        empty = PR.build_opening_turn(live, [], {"field": [0]}, facts,
                                      corpus=src.corpus)
        a = _execute(live, empty["actions"], plan, og, facts, src, None)
        b = _execute(live, pre["actions"], plan, og, facts, src, None)
        pol = POL.ResponsePolicy(mode="first_legal", budget=1)
        c = _execute(live, pre["actions"], plan, og, facts, src, pol)
        rec["empty"] = {"solved": bool(a.get("solved")),
                        "failure": (a.get("failure") or {}).get("reason")}
        rec["real_board"] = {"solved": bool(b.get("solved")),
                             "failure": (b.get("failure") or {}).get("reason"),
                             "steps_done": b.get("steps_done")}
        rec["real_board_opp_interference_1"] = {
            "solved": bool(c.get("solved")),
            "failure": (c.get("failure") or {}).get("reason"),
            "policy_used": pol.used,
            "outcome": ("verified" if c.get("solved") else
                        ("interrupted_with_interference"
                         if pol.used and c.get("failure") else
                         "interrupted_by_board" if c.get("failure")
                         else "goal_missing"))}
        rows.append(rec)
    out = {"schema": "r11_env_we_go_second_v1",
           "environment": "opponent (耀圣) goes first builds real endboard; "
                          "we (斩机) start turn 2 with 6-card available hand",
           "board_goal": board_goal, "our_goal": our_goal,
           "records": rows, "elapsed_sec": round(time.perf_counter() - t0, 3)}
    common.write_json(out_dir / "we_second_opponent_endboard.json", out)
    src.close()
    return out


if __name__ == "__main__":
    res = run()
    print(json.dumps({"records": len(res["records"]),
                      "elapsed": res["elapsed_sec"]}, ensure_ascii=False))
