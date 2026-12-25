"""R25.6 planner: r255 DFS with corrected field-trigger matching."""
from experiments.circular_v2.r255 import plan_state as PS
from experiments.circular_v2.r255 import planner as PL0
from . import plan_apply_fix as PA
from .planner_actions_fix import _next_actions, _normal_summon, _sig

DEFAULT_OPTS = dict(PL0.DEFAULT_OPTS)


def _rank(p):
    dep_cards = {d.get("from") for d in p.get("deps") or ()} | \
                {d.get("to") for d in p.get("deps") or ()}
    return (2 if p.get("deps") else 0) + \
        (1 if len(p.get("cards") or ()) >= 2 else 0) + \
        min(3, len(p.get("payoffs") or ())) + (1 if dep_cards else 0)


def plan_from_start(start_cards, universe, opts=None, require_steps=1):
    o = dict(DEFAULT_OPTS)
    if opts:
        o.update({k: v for k, v in opts.items() if v is not None})
    st0 = PS.init_state(universe)
    st0["prefer"] = [int(x) for x in start_cards] + \
        [int(x) for x in universe if int(x) not in start_cards]
    start = []
    for cid in start_cards:
        cid = int(cid)
        if cid not in st0["deck"]:
            PS.add_support(st0, cid, {"start_card": True})
        if not PS.ensure_hand(st0, cid):
            return {"plans": [], "error": "start_not_available",
                    "start": list(start_cards), "expanded": 0,
                    "universe_size": len(universe)}
        start.append(cid)
    st0["start"] = list(start)
    stack = [st0]
    seen, plans, seen_plans = set(), [], set()
    expanded = 0
    while stack and expanded < int(o["max_states"]) and \
            len(plans) < int(o["max_plans"]):
        st = stack.pop()
        sig = _sig(st)
        if sig in seen:
            continue
        seen.add(sig)
        expanded += 1
        if st["payoffs"] and len(st["steps"]) >= int(require_steps):
            plan = PL0.finish_plan(st, start)
            key = (tuple((s.get("op"), s.get("card"), s.get("effect"))
                         for s in plan["steps"]), tuple(plan["payoffs"]))
            if key not in seen_plans:
                seen_plans.add(key)
                plans.append(plan)
        if st["depth"] >= int(o["max_depth"]):
            continue
        actions = _next_actions(st, o)
        if len(actions) > 60:
            actions = actions[:60]
        nxt = []
        for cid, act, src, trig in actions:
            if act is None and trig.get("normal_summon"):
                ns = _normal_summon(st, cid)
                if ns is not None:
                    nxt.append(ns)
                continue
            if st["used"].get(act["hopt"], 0) >= int(act["hopt_n"]):
                continue
            if trig.get("need_open_hand"):
                st2 = PS.clone(st)
                if not PS.ensure_hand(st2, cid):
                    continue
                trig2 = dict(trig)
                trig2.pop("need_open_hand", None)
                for ns in PA.apply_action(st2, cid, act, "hand", trig2, o):
                    nxt.append(ns)
                continue
            for ns in PA.apply_action(st, cid, act, src, trig, o):
                nxt.append(ns)
        nxt.sort(key=lambda s: (-len(s["deps"]), -len(s["payoffs"]),
                                s["depth"]))
        stack.extend(reversed(nxt))
    plans.sort(key=lambda p: (-_rank(p), p["n_steps"]))
    return {"plans": plans, "expanded": expanded, "start": start,
            "universe_size": len(universe)}
