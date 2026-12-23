"""P0-D environment: we go first, opponent may use one hand interference."""
import json
import time

from ..r8.semantics import SemanticSource
from ..r10 import verify_summary as VS
from . import common, interference as IF, policies as POL, prefix_runner as PR
from . import semantics_r11, suppression as SUP


def _one(live, plan, goal, facts, src, policy, stop_on_goal=True):
    session, ev, resolved, corpus, owns = PR.new_session(
        live, src.corpus, "lua")
    try:
        res = PR.run_plan_session(
            session, ev, resolved, plan, goal, facts, active_player=0,
            other_policy=policy, stop_on_goal=stop_on_goal,
            auto_pass=False, max_prompts=700, corpus=src.corpus)
        return {"solved": bool(res["solved"]),
                "status": res["end_status"],
                "failure": res.get("failure"),
                "steps_done": res.get("steps_done"),
                "plan_length": res.get("plan_length"),
                "policy_log": policy.log if policy else [],
                "policy_used": policy.used if policy else 0}
    finally:
        session.close()
        if owns and hasattr(corpus, "close"):
            corpus.close()


def run(records=None, max_records=5, out_dir=None):
    out_dir = out_dir or common.ensure("environments")
    records = records if records is not None else SUP.load_records()
    semantics_r11.apply()
    src = SemanticSource("raw_lua_only")
    t0 = time.perf_counter()
    rows = []
    for rec in records[:max_records]:
        live, opp = SUP.opp_spec_from_record(rec)
        facts = SUP._facts_for(src, SUP._scope_codes(live, opp))
        plan = rec["plan_steps"]
        goal = rec["generated_from"]["goal"]
        base = _one(live, plan, goal, facts, src, None)
        row = {"endboard_id": rec.get("id"),
               "goal": rec["generated_from"]["goal_name"],
               "opp_hand": live["opp_hand"],
               "baseline": base, "budgets": {}}
        for budget in (1, 2):
            pol = POL.ResponsePolicy(mode="first_legal", budget=budget)
            br = _one(live, plan, goal, facts, src, pol)
            row["budgets"][str(budget)] = {
                **br, "outcome": ("verified" if br["solved"] else
                                  ("interrupted_with_interference"
                                   if pol.used and br["failure"] else
                                   "interrupted_by_board"
                                   if br["failure"] else "goal_missing"))}
        rows.append(row)
    summary = {"n": len(rows)}
    for key in ("baseline", "1", "2"):
        vals = [r["baseline"] if key == "baseline" else r["budgets"][key]
                for r in rows]
        solved = sum(1 for v in vals if v["solved"])
        summary[key] = {"success": solved,
                        "rate": round(solved / len(rows), 6) if rows else None,
                        "ci95": VS.wilson(solved, len(rows))}
    out = {"schema": "r11_env_hand_interference_v1",
           "environment": "we go first; opponent has 6-card available hand; "
                          "opponent may activate up to budget response cards",
           "records": rows, "summary": summary,
           "elapsed_sec": round(time.perf_counter() - t0, 3)}
    common.write_json(out_dir / "we_first_opponent_hand.json", out)
    src.close()
    return out


if __name__ == "__main__":
    res = run()
    print(json.dumps({"summary": res["summary"],
                      "elapsed": res["elapsed_sec"]}, ensure_ascii=False))
