"""P0-G: opponent tactic discovery on empty board vs real endboard."""
import json
import time
from collections import Counter

from ..r8.semantics import SemanticSource
from . import common, policies as POL, prefix_runner as PR, semantics_r11
from . import suppression as SUP


def plan_signature(plan):
    return tuple((s.get("op"), s.get("actor"), s.get("target"),
                  tuple(int(x) for x in (s.get("materials") or ())))
                 for s in plan)


def classify(empty_verified, board_b0, board_b1, replanned):
    if not empty_verified:
        return "search_incomplete_or_model_failure"
    if board_b0:
        return "unchanged_on_board"
    if board_b1:
        return "interference_only_blocks_with_policy_1"
    if replanned:
        return "replanned_success"
    return "blocked_on_board"


def run(records=None, goals=("yaosheng_hana", "yaosheng_pair"),
        max_records=6, out_dir=None):
    out_dir = out_dir or common.ensure("opponent_tactics")
    records = (records if records is not None else
               [json.loads(x) for x in (common.OUT / "endboards" /
                "endboards_E.jsonl").read_text(encoding="utf-8").splitlines()
                if x.strip()][:max_records])
    semantics_r11.apply()
    src = SemanticSource("raw_lua_only")
    t0 = time.perf_counter()
    rows = []
    for rec in records:
        for gname in goals:
            goal = SUP.GOALS[gname]
            od = "斩机" if gname.startswith("math") else None
            live, opp = SUP.opp_spec_from_record(rec, opp_deck_name=od)
            facts = SUP._facts_for(src, SUP._scope_codes(live, opp))
            prefix = rec["actions"]
            if od and od != (rec.get("opponent_meta") or {}).get("opp_deck"):
                prefix = PR.build_opening_turn(
                    live, rec["plan_steps"], rec["generated_from"]["goal"],
                    facts, corpus=src.corpus)["actions"]
            a = SUP.solve_opponent(opp, goal, src, facts)
            row = {"endboard_id": rec.get("id"), "goal": gname,
                   "opp_hand": live["opp_hand"],
                   "empty_status": a["status"],
                   "empty_verified": a["verified"],
                   "plan_signature": list(plan_signature(a["plan"]))
                   if a["verified"] else [],
                   "plan_steps": a["plan"] if a["verified"] else [],
                   "board": {}}
            if a["verified"]:
                empty = PR.build_opening_turn(
                    live, [], {"field": [0]}, facts, corpus=src.corpus)
                for budget in (0, 1):
                    pol = POL.ResponsePolicy(
                        mode="first_legal" if budget else "decline",
                        budget=budget)
                    br = SUP.execute(live, prefix, a["plan"], goal, facts, src,
                                     active_player=1, policy=pol)
                    row["board"][str(budget)] = {
                        "solved": br["solved"],
                        "outcome": ("verified" if br["solved"] else
                                    ("interrupted_with_interference"
                                     if pol.used and br.get("failure") else
                                     "interrupted_by_board"
                                     if br.get("failure") else "goal_missing")),
                        "policy_used": pol.used,
                        "failure": br.get("failure"),
                        "steps_done": br.get("steps_done"),
                    }
                row["class"] = classify(
                    a["verified"], row["board"]["0"]["solved"],
                    row["board"]["1"]["solved"], False)
            else:
                row["class"] = classify(False, False, False, False)
            rows.append(row)
    summary = {}
    for gname in goals:
        rr = [r for r in rows if r["goal"] == gname]
        summary[gname] = {
            "n": len(rr),
            "empty_verified": sum(1 for r in rr if r["empty_verified"]),
            "empty_unknown": sum(
                1 for r in rr if r["empty_status"] in
                ("budget_exhausted", "abstract_only")),
            "classes": dict(Counter(r["class"] for r in rr)),
            "board_b0_solved": sum(
                1 for r in rr if (r.get("board") or {}).get("0", {}).get(
                    "solved")),
            "board_b1_solved": sum(
                1 for r in rr if (r.get("board") or {}).get("1", {}).get(
                    "solved")),
        }
    out = {"schema": "r11_opponent_tactics_v1",
           "goals": list(goals), "records": rows, "summary": summary,
           "elapsed_sec": round(time.perf_counter() - t0, 3)}
    common.write_json(out_dir / "opponent_tactics.json", out)
    src.close()
    return out


if __name__ == "__main__":
    res = run()
    print(json.dumps({"summary": res["summary"],
                      "elapsed": res["elapsed_sec"]}, ensure_ascii=False))
