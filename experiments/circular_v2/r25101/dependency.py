"""Action dependency graph, entity roles and backward slicing for routes."""
from experiments.circular_v2.r25101 import route_model as RM


def _step_cids(s):
    out = []
    for k in ("card", "target"):
        if s.get(k) is not None:
            out.append(int(s[k]))
    for k in ("search", "discard", "targets", "materials"):
        for c in s.get(k) or ():
            if c is not None:
                out.append(int(c))
    for c in s.get("costs") or ():
        if c.get("cid") is not None:
            out.append(int(c["cid"]))
    return out


def step_roles(step):
    """Extract concrete role records of one route step."""
    out = []
    op = step.get("op")
    card = step.get("card")
    if op == "normal_summon":
        out.append({"role": "normal_summon", "cid": card})
    elif op and op.endswith("_summon"):
        for c in step.get("materials") or ():
            if c is not None:
                out.append({"role": "material", "cid": int(c),
                            "into": step.get("target"), "kind": op[:-7]})
        if step.get("target") is not None:
            out.append({"role": "summoned", "cid": int(step["target"])})
    elif op in ("activate", "trigger"):
        out.append({"role": "effect", "cid": card, "effect": step.get("effect")})
    for c in step.get("search") or ():
        if c is not None:
            out.append({"role": "search_result", "cid": int(c)})
        else:
            out.append({"role": "search_result", "cid": None})
    for c in step.get("discard") or ():
        out.append({"role": "discard", "cid": None if c is None else int(c)})
    for c in step.get("targets") or ():
        if c is not None:
            out.append({"role": "target", "cid": int(c)})
    for c in step.get("materials") or ():
        if c is not None:
            out.append({"role": "fusion_material", "cid": int(c),
                        "into": step.get("target")})
    for c in step.get("costs") or ():
        if c.get("cid") is not None:
            out.append({"role": "cost", "cid": int(c["cid"])})
    return out


def entity_roles(route, cid=None):
    """Map cid -> list of (step_index, role record)."""
    roles = {}
    for i, s in enumerate(route.get("steps") or ()):
        for r in step_roles(s):
            if r.get("cid") is None:
                continue
            roles.setdefault(int(r["cid"]), []).append((i, r))
    if cid is not None:
        return roles.get(int(cid), [])
    return roles


def action_dependency_graph(route):
    """Edges i->j when step j consumes an entity produced by step i."""
    steps = route.get("steps") or ()
    producers = {}
    edges = {i: [] for i in range(len(steps))}
    for j, s in enumerate(steps):
        for r in step_roles(s):
            cid = r.get("cid")
            if cid is None:
                continue
            for i in producers.get(cid, ()):
                if i < j and j not in edges[i]:
                    edges[i].append(j)
        for r in step_roles(s):
            if r.get("role") in ("search_result", "summoned", "normal_summon",
                                 "discard", "effect", "material",
                                 "fusion_material"):
                cid = r.get("cid")
                if cid is not None:
                    producers.setdefault(cid, set()).add(j)
    return {str(k): v for k, v in edges.items()}


def searched_entity(pool, route):
    """Return (step_index, cid, filter) for the first concrete search."""
    steps = route.get("steps") or ()
    for i, s in enumerate(steps):
        if s.get("op") in ("activate", "trigger"):
            for c in s.get("search") or ():
                if c is not None:
                    flt = {}
                    card = s.get("card")
                    for a in pool.actions(int(card)) if card else ():
                        if a.get("eid") != s.get("effect"):
                            continue
                        for m in a.get("moves") or ():
                            if m.get("op") == "search":
                                flt = m.get("filter") or {}
                                break
                    return i, int(c), flt
    return None


def replacement_plan(pool, route):
    """Identify searched entity, downstream roles and replaceable actions."""
    se = searched_entity(pool, route)
    if not se:
        return {"ok": False, "reason": "no_concrete_search"}
    idx, cid, flt = se
    roles = entity_roles(route, cid)
    role_names = sorted({r["role"] for _, r in roles})
    return {
        "ok": True, "search_step": idx, "entity": cid,
        "search_filter": flt, "roles": role_names,
        "role_steps": [{"step": i, "role": r["role"],
                        "into": r.get("into"), "effect": r.get("effect")}
                       for i, r in roles],
        "prefix_steps": list(range(0, idx + 1)),
        "suffix_steps": list(range(idx + 1, len(route.get("steps") or ()))),
        "dependency_graph": action_dependency_graph(route),
        "goal": RM.route_predicates(route),
        "can_skip_normal": ("normal_summon" in role_names),
    }


def backward_slice(route, goal_steps=None):
    """Backward slice from goal steps over the dependency graph."""
    steps = route.get("steps") or ()
    edges = action_dependency_graph(route)
    if goal_steps is None:
        goal_steps = [len(steps) - 1] if steps else []
    need, stack = set(int(g) for g in goal_steps), list(goal_steps)
    while stack:
        j = int(stack.pop())
        for i in range(j):
            if j in edges.get(str(i), ()):
                if i not in need:
                    need.add(i)
                    stack.append(i)
    return sorted(need)


def goal_predicates(route):
    return RM.route_predicates(route)
