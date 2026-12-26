"""Virtual exhaustive planner engine."""
from collections import deque


def _apply(state, act):
    res, caps, used = state
    if act["name"] in used:
        return None
    if any(res.get(k, 0) < v for k, v in (act.get("pre") or {}).items()):
        return None
    r = dict(res)
    for k, v in (act.get("consume") or {}).items():
        r[k] = r.get(k, 0) - v
        if r[k] < 0:
            return None
    for k, v in (act.get("gain") or {}).items():
        r[k] = r.get(k, 0) + v
    return (r, frozenset(set(caps) | set(act.get("caps") or ())),
            frozenset(set(used) | {act["name"]}))


def exhaustive(init, actions, goal_caps, max_depth=5):
    start = (dict(init), frozenset(), frozenset())
    seen = {(tuple(sorted(init.items())), frozenset(), frozenset())}
    q = deque([(start, [])])
    out = []
    while q:
        (res, caps, used), path = q.popleft()
        if goal_caps.issubset(caps):
            out.append({"resources": res, "caps": sorted(caps),
                        "path": path})
        if len(path) >= max_depth:
            continue
        for act in actions:
            ns = _apply((res, caps, used), act)
            if ns is None:
                continue
            k = (tuple(sorted(ns[0].items())), ns[1], ns[2])
            if k in seen:
                continue
            seen.add(k)
            q.append((ns, path + [act["name"]]))
    return out
