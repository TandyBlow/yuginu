"""Measured route and removal search cases."""
import hashlib
import json
import time
import tracemalloc

from .card_data import DIA, NINE, NINE_NAMES
from .diff_test import differential
from .resources import summarize
from .scenarios import make_scenario
from .solver import solve
from .trace import trace_route

ROUTE_CASES = [
    ("primary", "primary", "passive"),
    ("keep_normal_summon", "keep_normal_summon", "passive"),
    ("heatsoul_draw", "heatsoul_draw", "passive"),
    ("ringribo", "ringribo", "passive"),
    ("opp_send", "opp_send", "send"),
    ("opp_negate", "opp_negate", "negate"),
]


def _measured_solve(spec, goal, nodes, timeout, depth):
    tracemalloc.start()
    t0 = time.perf_counter()
    res = solve(spec, goal, max_nodes=nodes, max_depth=depth, timeout=timeout)
    elapsed = round(time.perf_counter() - t0, 4)
    cur, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    mem = {"peak_kb": round(peak / 1024.0, 1),
           "retained_kb": round(cur / 1024.0, 1)}
    return res, elapsed, mem


def diff_summary(d):
    return {
        "equal": d["equal"], "steps_compared": d["steps_compared"],
        "first_diff": d["first_diff"],
        "digest_lua": d["digest_lua"], "digest_v2": d["digest_v2"],
        "lua_fallbacks": d["lua"]["fallbacks"],
        "v2_fallbacks": d["v2"]["fallbacks"],
        "reproducer": d["reproducer"],
    }


def _activated_codes(events):
    return sorted({e["code"] for e in events if e.get("kind") == "chain_activate"})


def run_routes(nodes, timeout, depth):
    records = []
    for name, goal, opp in ROUTE_CASES:
        spec = make_scenario(name=name, opp=opp)
        res, elapsed, mem = _measured_solve(spec, goal, nodes, timeout, depth)
        stats = dict(res["stats"])
        stats["elapsed_sec"] = elapsed
        rec = {
            "name": name, "goal": goal, "opp_policy": opp,
            "status": res["status"], "stats": stats, "memory": mem,
            "spec": {"seed": spec["seed"], "hand": spec["hand"],
                     "deck": spec["deck"], "deck_size": len(spec["deck"]),
                     "extra": spec["extra"], "opp_hand": spec["opp_hand"],
                     "opp_mzone": spec["opp_mzone"],
                     "opp_szone": spec["opp_szone"],
                     "opp_deck": spec["opp_deck"]},
        }
        sol = res["solution"]
        if sol is not None:
            prefix = sol["prefix"]
            tr = trace_route(spec, "v2", prefix, goal=goal)
            rec.update(
                prefix_len=len(prefix),
                prefix_sha256=hashlib.sha256(json.dumps(
                    prefix, sort_keys=True, ensure_ascii=True).encode()).hexdigest(),
                goal_hit=tr["goal"], final=tr["final"], steps=tr["steps"],
                activated=tr["activated"], interference=tr["interference"],
                remaining=tr["remaining"], trace_fallbacks=tr["script_fallbacks"],
                differential=diff_summary(differential(spec, prefix)),
            )
        else:
            rec["root_status"] = res.get("root_status")
        records.append(rec)
    return records


def run_dependency_checks(nodes=400, timeout=8.0, depth=140):
    spec = make_scenario(name="remove_dia_negate", remove=DIA, opp="negate")
    res, elapsed, mem = _measured_solve(spec, "opp_negate", nodes, timeout, depth)
    stats = dict(res["stats"])
    stats["elapsed_sec"] = elapsed
    return [{
        "name": "remove_DIA_granted_negate", "card_id": DIA,
        "card": NINE_NAMES[DIA], "goal": "opp_negate",
        "status": res["status"], "solution_found": res["solution"] is not None,
        "stats": stats, "memory": mem, "root_status": res.get("root_status"),
        "reason": "目标要求发动径武②赋予的无效效果（desc_code=17946349）",
    }]


def run_removals(nodes, timeout, depth):
    records = []
    for rem in NINE:
        spec = make_scenario(name=f"remove_{rem}", remove=rem)
        res, elapsed, mem = _measured_solve(spec, "primary", nodes, timeout, depth)
        stats = dict(res["stats"])
        stats["elapsed_sec"] = elapsed
        rec = {"card_id": rem, "card": NINE_NAMES[rem],
               "status": res["status"], "stats": stats, "memory": mem,
               "initial": {"hand": spec["hand"], "deck": spec["deck"],
                           "extra": spec["extra"]},
               "root_status": res.get("root_status")}
        sol = res["solution"]
        if sol is not None:
            sm = summarize(sol["snapshot"])
            rec.update(prefix_len=len(sol["prefix"]), goal_hit=sol["goal"],
                       activated_codes=_activated_codes(sol["events"]),
                       final={k: sm[k] for k in (
                           "hand_net", "field", "szone", "grave", "removed",
                           "materials", "normal_summon_activity", "lp")})
        records.append(rec)
    return records
