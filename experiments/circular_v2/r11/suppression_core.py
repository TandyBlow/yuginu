"""Core helpers for R11 counterfactual suppression experiments."""
import json
import time
from collections import Counter

from ..r8 import core
from ..r8.goalcheck import goal_holds
from ..r8.semantics import SemanticSource
from ..r9 import solver as r9solver
from ..r10 import routes as R
from . import common, interference as IF, policies as POL, prefix_runner as PR
from . import semantics_r11, snapshot_r11 as S11

GOALS = {
    "yaosheng_hana": R.HANA,
    "yaosheng_pair": R.PAIR,
    "yaosheng_full": R.FULL,
    "math_code": {"field": [39138610]},
    "math_darkfluid": {"field": [68934651]},
    "math_laplace": {"field": [88021907]},
}
_FACTS = {}


def _facts_for(src, codes):
    key = tuple(sorted(set(int(x) for x in codes)))
    if key not in _FACTS:
        fx = src.load_all(list(key))
        from ..r9 import patches as r9p
        r9p.enrich_facts(src, fx)
        _FACTS[key] = fx
    return _FACTS[key]


def opp_spec_from_record(rec, opp_deck_name=None, seed_shift=0):
    if opp_deck_name:
        from ..r6.core import load_r6_deck
        from . import endboards as EB
        sp, _ = EB.make_duel_spec(
            Counter(rec["initial_full_deck_order"]),
            rec["initial_extra"], int(rec["generated_from"]["seed"]),
            opp_deck=opp_deck_name)
        live = sp
    else:
        live = IF.spec_from_record(rec)
    seed = int(rec["generated_from"]["seed"]) + int(seed_shift)
    opp = {"name": "opp_solver", "seed": seed,
           "hand": list(live["opp_hand"]),
           "deck": list(live["opp_deck"]),
           "extra": list(live["opp_extra"]),
           "opp_hand": [], "opp_deck": [], "opp_extra": [],
           "opp_mzone": [], "opp_szone": [], "opp_policy": {"mode": "passive"},
           "forbidden": set(), "forbidden_action_only": False,
           "turn_limit": 2, "self_player": 0, "first_player": 0,
           "rules": {}}
    return live, opp


def _scope_codes(live, opp):
    out = set()
    for sp in (live, opp):
        for k in ("hand", "deck", "extra"):
            out.update(int(x) for x in sp.get(k, ()))
    return out


def solve_opponent(opp, goal, src, facts, algorithm="greedy",
                   heuristic="goal_count", max_exp=1500, time_limit=8.0):
    row = r9solver.solve_goal(
        opp, goal, src, facts, declared_hand=opp["hand"],
        algorithm=algorithm, heuristic=heuristic,
        max_expansions=max_exp, time_limit=time_limit)
    return {"status": row["status"], "verified": row["status"] == "engine_verified",
            "plan": row["plan"]["steps"], "stats": row["plan"]["stats"],
            "exec": {k: (row.get("exec") or {}).get(k)
                     for k in ("solved", "failure", "steps_done")}}


def execute(live_spec, prefix_actions, plan, goal, facts, src,
            active_player=1, policy=None, stop_on_goal=True,
            max_prompts=600):
    rp = PR.replay_prefix(live_spec, prefix_actions, corpus=src.corpus)
    if not rp.get("ok"):
        return {"ok": False, "reason": rp.get("reason"), "solved": False,
                "policy_log": policy.log if policy else []}
    res = PR.run_plan_session(
        rp["session"], rp["ev"], live_spec, plan, goal, facts,
        active_player=active_player, other_policy=policy,
        stop_on_goal=stop_on_goal, auto_pass=False,
        max_prompts=max_prompts, corpus=src.corpus)
    rp["session"].close()
    if rp.get("owns_corpus") and hasattr(rp.get("corpus"), "close"):
        rp["corpus"].close()
    final_state = S11.full_state(res["snap"])
    return {"ok": True, "solved": bool(res["solved"]),
            "status": res["end_status"], "failure": res.get("failure"),
            "steps_done": res.get("steps_done"),
            "plan_length": res.get("plan_length"),
            "policy_log": policy.log if policy else [],
            "policy_used": policy.used if policy else 0,
            "final_state": final_state, "actions": res["actions"],
            "prompts": res["prompts"]}


def _extract_extra_usage(state, opp_extra):
    codes = set(int(x) for x in opp_extra)
    z = (state.get("zones") or {}).get("1") or {}
    used = set()
    for name in ("mzone", "grave", "removed", "hand"):
        for c in z.get(name, ()):
            if int(c["code"]) in codes:
                used.add(int(c["code"]))
    return sorted(used)



def load_records(path=None):
    path = path or (common.OUT / "endboards" / "endboards_E.jsonl")
    return [json.loads(x) for x in
            path.read_text(encoding="utf-8").splitlines() if x.strip()]
