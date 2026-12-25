"""Independent brute-force verifier for the virtual A-T scenarios."""


def _d(d):
    return {str(k): int(v) for k, v in (d or {}).items() if v}


def _step_ok(a, st, mode, actions):
    if mode != "co_usable":
        if a.get("must_be_first") and st["steps"] > 0:
            return False
        for oid, oa in actions.items():
            if oa.get("must_be_first") and oid != a["id"]                     and st["used"].get(oid, 0) == 0 and oid not in st["disabled"]:
                return False
    if mode != "co_usable":
        for p in a.get("prereq", ()):
            if st["used"].get(p, 0) == 0:
                return False
    u = a.get("uses", 1)
    if u is not None and st["used"].get(a["id"], 0) >= int(u):
        return False
    if u is None and st["used"].get(a["id"], 0) >= 20:
        return False
    for k, v in _d(a.get("requires_resources")).items():
        if st["res"].get(k, 0) < v:
            return False
    for k, v in _d(a.get("costs")).items():
        if st["res"].get(k, 0) < v:
            return False
    g = a.get("group")
    if g:
        lim = int(a.get("group_limit", 1))
        if st["groups"].get(g, 0) >= lim:
            return False
    return True


def _apply(a, st, mode):
    st = {"steps": st["steps"] + 1, "used": dict(st["used"]),
          "res": dict(st["res"]), "events": dict(st["events"]),
          "targets": dict(st["targets"]), "groups": dict(st["groups"]),
          "disabled": set(st["disabled"])}
    st["used"][a["id"]] = st["used"].get(a["id"], 0) + 1
    for k, v in _d(a.get("costs")).items():
        st["res"][k] = st["res"].get(k, 0) - v
        if st["res"][k] <= 0:
            st["res"].pop(k, None)
    g = a.get("group")
    if g:
        st["groups"][g] = st["groups"].get(g, 0) + 1
    use_ev = mode in ("opponent", "resolved")
    use_tg = mode in ("opponent", "resolved")
    if use_ev and a.get("event_options"):
        opts = a["event_options"]
        if "any" in opts:
            key = next((k for k in sorted(st["events"])
                        if st["events"][k] > 0), None)
            if key is None:
                return None
        else:
            key = next((k for k in opts if st["events"].get(k, 0) > 0), None)
            if key is None:
                return None
        st["events"][key] -= 1
        if st["events"][key] == 0:
            st["events"].pop(key, None)
    if use_tg and a.get("targets"):
        need = _d(a["targets"])
        if any(st["targets"].get(k, 0) < v for k, v in need.items()):
            return None
        if a.get("targets_all"):
            for k in list(need):
                st["targets"][k] = 0
        else:
            for k, v in need.items():
                st["targets"][k] -= v
    success = bool(a.get("success", True))
    if success:
        for k, v in _d(a.get("grants")).items():
            st["res"][k] = st["res"].get(k, 0) + v
        for e in a.get("provides_events") or ():
            st["events"][e] = st["events"].get(e, 0) + 1
        if mode != "co_usable":
            st["disabled"].update(a.get("destroys") or ())
            st["disabled"].update(a.get("disables") or ())
    return st


def brute_independent(scenario):
    init = _d(scenario.get("initial_resources"))
    total = 0
    for a in scenario["actions"]:
        if not a.get("impedance"):
            continue
        u = a.get("uses", 1)
        if u is not None:
            total += int(u)
        else:
            costs = _d(a.get("costs"))
            if costs:
                total += min(init.get(k, 0) // v for k, v in costs.items())
            else:
                total += 1
    return total


def _max_depth(scenario):
    total = 0
    for a in scenario["actions"]:
        if a.get("impedance"):
            u = a.get("uses", 1)
            total += int(u) if u is not None else min(
                4, sum(int(v) for v in (a.get("costs") or {}).values())
                and max(int(v) for v in (scenario.get("initial_resources") or
                                         {}).values() or [1]) or 1)
    return max(1, total + 1)


def brute(scenario, mode="temporal"):
    actions = {a["id"]: a for a in scenario["actions"]}
    ids = sorted(actions)
    init = {"steps": 0, "used": {}, "res": _d(scenario.get("initial_resources")),
            "events": _d(scenario.get("events")),
            "targets": _d(scenario.get("targets")), "groups": {},
            "disabled": set()}
    best = [0]
    depth = _max_depth(scenario)

    def rec(st, score):
        if score > best[0]:
            best[0] = score
        if st["steps"] >= depth:
            return
        for aid in ids:
            if aid in st["disabled"]:
                continue
            a = actions[aid]
            if not _step_ok(a, st, mode, actions):
                continue
            nst = _apply(a, st, mode)
            if nst is None:
                continue
            gain = 1 if a.get("impedance") else 0
            if mode == "resolved" and not a.get("success", True):
                gain = 0
            rec(nst, score + gain)

    if mode == "independent":
        return brute_independent(scenario)
    rec(init, 0)
    return best[0]


def verify_all(scenarios):
    out = {}
    for k, v in scenarios.items():
        if k.startswith("_") or k == "R" or "contexts" in v:
            continue
        out[k] = {
            "independent": brute(v, "independent"),
            "co_usable": brute(v, "co_usable"),
            "temporal": brute(v, "temporal"),
            "opponent": brute(v, "opponent"),
            "resolved": brute(v, "resolved"),
        }
    return out
