"""Pure helpers for the R25 constraint solver."""


def norm_res(d):
    return tuple(sorted((str(k), int(v)) for k, v in (d or {}).items() if v))


def res_dict(t):
    return dict(t)


def sub_res(res, cost):
    d = res_dict(res)
    for k, v in cost:
        if d.get(k, 0) < v:
            return None
        d[k] -= v
        if d[k] == 0:
            del d[k]
    return tuple(sorted(d.items()))


def add_res(res, grant):
    d = res_dict(res)
    for k, v in grant:
        d[k] = d.get(k, 0) + v
    return tuple(sorted(d.items()))


def event_choices(action, events):
    opts = list(action.get("event_options") or ())
    if not opts:
        return [None]
    if "any" in opts:
        return ["any"] if sum(events.values()) > 0 else []
    return [o for o in opts if events.get(o, 0) > 0]


def consume_event(events, chosen):
    d = dict(events)
    if chosen == "any":
        key = next((k for k in sorted(d) if d[k] > 0), None)
        if key is None:
            return None
    else:
        key = chosen
    d[key] -= 1
    if d[key] == 0:
        del d[key]
    return tuple(sorted(d.items()))


def max_uses(action):
    u = action.get("uses", 1)
    return None if u is None else int(u)


def independent_cap(action, initial_res):
    u = max_uses(action)
    if u is not None:
        return u
    costs = norm_res(action.get("costs"))
    if not costs:
        return 1
    caps = [initial_res.get(k, 0) // v for k, v in costs]
    return max(0, min(caps)) if caps else 1
