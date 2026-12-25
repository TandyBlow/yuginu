"""Shared helpers for R25.2 experiment runners."""
import json
import time
from collections import Counter

from . import backward as B
from . import backward_setup as BS
from . import paths as P
from . import verify as V


def deck_path():
    return P.R25_OUT / "decks" / "zhanji_r25_40_15.ydk"


def load_deck():
    return P.read_ydk(deck_path())


def select_plan(solutions):
    return min(solutions, key=lambda s: (
        sum((s.get("hand_req") or {}).values()),
        len(s.get("steps") or ()), s.get("plan_hash") or ""))


def solution_brief(sol):
    return {
        "plan_hash": sol.get("plan_hash"),
        "hand_req": sol.get("hand_req"),
        "hand_size": sol.get("hand_size"),
        "deck_used": sol.get("deck_used"),
        "extra_used": sol.get("extra_used"),
        "steps": sol.get("steps"),
        "metrics": sol.get("metrics"),
        "final": sol.get("final"),
        "order_nodes": sol.get("order_nodes"),
    }


def compact_verify(vr, trace_limit=80):
    vr = dict(vr or {})
    tr = vr.get("trace") or []
    vr["trace"] = tr[-trace_limit:]
    return vr


def solve_verify(deck, goal, hand=None, field=(), grave=(), szone=(),
                 budget=150000, max_hand=None, max_solutions=24,
                 max_order_nodes=30000, do_verify=True, probe=True,
                 probe_detach_cid=None, select="min_hand"):
    t0 = time.time()
    res = B.solve(deck, goal, hand=hand, field=field, grave=grave,
                  szone=szone, max_hand=max_hand, budget=budget,
                  max_order_nodes=max_order_nodes,
                  max_solutions=max_solutions)
    wall = time.time() - t0
    sols = res.get("solutions") or []
    out = {"solver_stats": res.get("stats"),
           "solver_wall_s": round(wall, 3),
           "solutions_count": len(sols),
           "solutions_brief": [solution_brief(s) for s in sols[:12]],
           "failures_sample": (res.get("failures") or [])[:5],
           "hand_mode": res.get("hand_mode"),
           "ok": bool(res.get("ok"))}
    if not sols:
        out["selected"] = None
        return out
    plan = select_plan(sols) if select == "min_hand" else sols[0]
    ph_pre = BS._plan_hash(plan["steps"])
    out["selected"] = solution_brief(plan)
    out["selected_full"] = plan
    out["plan_hash_pre_engine"] = ph_pre
    if do_verify:
        t1 = time.time()
        vr = V.verify_plan(
            deck, plan, hand=hand, field=field, grave=grave, szone=szone,
            material_card=goal.get("material_card"),
            material_filter=goal.get("material_filter"),
            probe=probe, probe_detach_cid=probe_detach_cid)
        out["engine_verify_s"] = round(time.time() - t1, 3)
        out["verification"] = compact_verify(vr)
    return out


def hand_from_req(hand_req):
    c = Counter({int(k): int(v) for k, v in (hand_req or {}).items()})
    return list(c.elements())


def save_json(name, obj):
    P.ensure()
    path = P.OUT / name
    P.write_json(path, obj)
    return str(path)
