"""Bounded pure-forward baseline over the same schemas and executor."""
import itertools
import time
from collections import deque

from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r251 import procedures as PR

from . import executor as EX
from . import schema as S
from . import world as W


def _cost_options(world, schema, cid, zone):
    out = [[]]
    for cost in schema.get("costs") or ():
        cn = cost.get("cost")
        opts = []
        if cn == "detach":
            opts = [{"cid": cid, "zone": zone}]
        elif cost.get("self") or cn in ("banish_self", "send_self_to_grave"):
            opts = [{"cid": cid, "zone": zone}]
        else:
            zones = cost.get("zones") or ["HAND"]
            for z in zones:
                for eid in world.zones.get(z, ()):
                    c = world.ents[eid]["cid"]
                    if S.matches_filter(c, cost.get("filter") or {}):
                        opts.append({"cid": c, "zone": z})
        if not opts:
            return []
        out = [a + [b] for a in out for b in opts]
    return out


def _card_options(world, zone, flt):
    out = []
    for eid in world.zones.get(zone, ()):
        c = world.ents[eid]["cid"]
        if S.matches_filter(c, flt or {}):
            out.append(c)
    return out


def _effect_steps(world, schema, cid, zone):
    if schema.get("unmodeled"):
        return []
    if not (schema.get("self_special") or schema.get("revive") or
            schema.get("search") or schema.get("trigger")):
        return []
    op = "trigger" if schema.get("trigger") else "activate"
    cost_choices = _cost_options(world, schema, cid, zone)
    if not cost_choices:
        return []
    target_choices = [None]
    if schema.get("revive"):
        f = schema["revive"].get("filter") or {}
        target_choices = _card_options(world, "GRAVE", f) or [None]
    search_choices = [None]
    if schema.get("search"):
        f = schema["search"].get("filter") or {}
        search_choices = _card_options(world, "DECK", f) or [None]
    out = []
    for costs in cost_choices:
        for t in target_choices:
            for s in search_choices:
                step = {"op": op, "card": cid, "effect": schema["effect"],
                        "source_zone": zone, "costs": costs}
                if t is not None:
                    step["targets"] = [t]
                if s is not None:
                    step["search"] = [s]
                out.append(step)
    return out


def _xyz_steps(world, goal):
    target = int(goal["target"])
    if not any(world.ents[e]["cid"] == target for e in world.zones["EXTRA"]):
        return []
    spec = PR.procedure(target)
    if spec.get("kind") != "xyz":
        return []
    lv, cnt = spec.get("level"), spec.get("count")
    filt = spec.get("filter") or {}
    if not isinstance(lv, int) or not isinstance(cnt, int) or cnt > 4:
        return []
    cands = []
    for eid in world.zones["MZONE"]:
        c = world.ents[eid]["cid"]
        if C.level(c) == lv and S.matches_filter(c, filt):
            cands.append(eid)
    out, seen = [], set()
    for combo in itertools.combinations(cands, cnt):
        mats = tuple(sorted(world.ents[e]["cid"] for e in combo))
        if mats in seen:
            continue
        seen.add(mats)
        out.append({"op": "xyz_summon", "target": target,
                    "materials": list(mats)})
    return out


def forward_search(deck, goal, hand, field=(), grave=(), szone=(),
                   budget=2000, max_depth=8):
    t0 = time.time()
    w0 = W.World(deck, hand=hand, field=field, grave=grave, szone=szone)
    q = deque([(w0, [])])
    seen = {w0.sig()}
    nodes = actions = 0
    first_node = None
    while q and nodes < budget:
        w, path = q.popleft()
        nodes += 1
        ok, _ = EX.check_goal(w, goal)
        if ok:
            first_node = nodes
            return {"ok": True, "nodes": nodes, "actions": actions,
                    "depth": len(path), "steps": path,
                    "first_solution_node": first_node,
                    "elapsed_s": round(time.time() - t0, 3),
                    "budget_exhausted": False, "max_depth": max_depth}
        if len(path) >= max_depth:
            continue
        steps = []
        for eid in w.zones["HAND"]:
            c = w.ents[eid]["cid"]
            if C.is_monster(c) and not C.is_extra(c) and C.level(c) <= 4:
                steps.append({"op": "normal_summon", "card": c})
        for zone in ("HAND", "MZONE", "GRAVE", "SZONE"):
            for eid in list(w.zones.get(zone, ())):
                c = w.ents[eid]["cid"]
                for schema in S.card_schemas(c):
                    if schema and (not schema["source_zones"] or
                                   zone in schema["source_zones"]):
                        steps.extend(_effect_steps(w, schema, c, zone))
        steps.extend(_xyz_steps(w, goal))
        for st in steps:
            actions += 1
            nw, err = EX.run_step(w, st)
            if nw is None:
                continue
            sig = nw.sig()
            if sig in seen:
                continue
            seen.add(sig)
            q.append((nw, path + [st]))
    return {"ok": False, "nodes": nodes, "actions": actions,
            "depth": None, "steps": [], "first_solution_node": None,
            "elapsed_s": round(time.time() - t0, 3),
            "budget_exhausted": nodes >= budget, "max_depth": max_depth,
            "states_seen": len(seen)}
