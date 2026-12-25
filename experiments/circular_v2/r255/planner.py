"""Generic multi-step DFS planner over normalized semantic actions."""
from collections import Counter

from experiments.circular_v2.r251 import cards as C
from . import plan_state as PS, plan_apply as PA, semantics as SM
from .planner_actions import _next_actions, _normal_summon, _sig

DEFAULT_OPTS = {"max_depth": 3, "max_states": 120, "max_plans": 8,
                "target_cap": 3, "allow_normal": True, "cost_cap": 3}


def _series(st):
    seq, deps, ext = [], [], list(st.get("external") or ())
    cards = []
    for s in st["steps"]:
        cid = int(s.get("card"))
        if cid not in cards:
            cards.append(cid)
        for c in s.get("costs") or ():
            if int(c["cid"]) not in cards:
                cards.append(int(c["cid"]))
        for key in ("targets", "search", "discard"):
            for t in s.get(key) or ():
                if t and int(t) not in cards:
                    cards.append(int(t))
    for c in st["hand_init"]:
        if int(c) not in cards:
            cards.append(int(c))
    for c in st["support"]:
        if int(c) not in cards:
            cards.append(int(c))
    for o in st["outcomes"]:
        for d in o.get("deps") or ():
            if d not in deps:
                deps.append(d)
    deps.extend(d for d in st["deps"] if d not in deps)
    for e in st.get("external") or ():
        if not any(x.get("kind") == e.get("kind") and
                   x.get("card") == e.get("card") and
                   x.get("cid") == e.get("cid") for x in ext):
            ext.append(e)
    return seq, cards, deps, ext


def finish_plan(st, start=None):
    _, cards, deps, ext = _series(st)
    zones = {k: {str(c): n for c, n in st[k].items() if n > 0}
             for k in ("hand", "deck", "grave", "field", "szone", "extra",
                       "removed")}
    cards = [int(x) for x in cards]
    prov = {str(k): sorted(v) for k, v in st["prov"].items()}
    return {
        "start": [int(x) for x in (start or ())],
        "cards": cards,
        "steps": [dict(s) for s in st["steps"]],
        "outcomes": [dict(o) for o in st["outcomes"]],
        "payoffs": list(st["payoffs"]),
        "deps": deps,
        "external": ext,
        "support": [{"cid": int(k), "count": int(v)}
                    for k, v in sorted(st["support"].items())],
        "support_log": list(st["support_log"]),
        "hand_init": [int(x) for x in st["hand_init"]],
        "normal_used": bool(st["normal_used"]),
        "depth": int(st["depth"]),
        "prov": prov,
        "zones": zones,
        "n_steps": len(st["steps"]),
    }


def plan_from_start(start_cards, universe, opts=None):
    """DFS synthesize plans starting from start cards already in hand."""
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
        before = st0["hand_used"]
        if not PS.ensure_hand(st0, cid):
            return {"plans": [], "error": "start_not_available",
                    "start": start_cards}
        start.append(cid)
    st0["start"] = list(start)
    stack = [st0]
    seen = set()
    plans = []
    seen_plans = set()
    expanded = 0
    while stack and expanded < int(o["max_states"]) and \
            len(plans) < int(o["max_plans"]):
        st = stack.pop()
        sig = _sig(st)
        if sig in seen:
            continue
        seen.add(sig)
        expanded += 1
        if st["payoffs"] and st["steps"]:
            plan = finish_plan(st, start)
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
        # stable ordering: prefer trigger chains then activate
        nxt.sort(key=lambda s: (-len(s["deps"]), -len(s["payoffs"]),
                                s["depth"]))
        stack.extend(reversed(nxt))
    plans.sort(key=lambda p: (-_rank(p), p["n_steps"]))
    return {"plans": plans, "expanded": expanded, "start": start,
            "universe_size": len(universe)}


def _rank(p):
    dep_cards = {d.get("from") for d in p.get("deps") or ()} | \
                {d.get("to") for d in p.get("deps") or ()}
    return (2 if p.get("deps") else 0) + \
        (1 if len(p.get("cards") or ()) >= 2 else 0) + \
        min(3, len(p.get("payoffs") or ())) + (1 if dep_cards else 0)


def plan_any_starter(universe, opts=None, starters=None, limit_plans=40):
    """Enumerate starters from universe and synthesize plans."""
    o = dict(DEFAULT_OPTS)
    if opts:
        o.update({k: v for k, v in opts.items() if v is not None})
    start_ids = [int(x) for x in (starters or universe)]
    out, tried = [], 0
    for cid in start_ids:
        acts = SM.card_actions(cid)
        if not acts:
            continue
        tried += 1
        r = plan_from_start([cid], universe, o)
        for p in r["plans"]:
            p["starter"] = cid
            out.append(p)
        if len(out) >= limit_plans:
            break
    out.sort(key=lambda p: (-_rank(p), p["n_steps"], p.get("starter")))
    return {"plans": out[:limit_plans], "tried_starters": tried,
            "universe_size": len(universe)}
