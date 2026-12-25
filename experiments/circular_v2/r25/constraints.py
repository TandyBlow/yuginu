"""Shared-resource and timing solver for virtual terminal capabilities.

Action fields: impedance, uses, costs, grants, event_options, provides_events,
targets, consumes_targets, targets_all, group, group_limit, destroys, disables,
prereq, must_be_first, success. No card ids or names are interpreted here.
"""
from functools import lru_cache

from .constraints_util import (add_res, consume_event, event_choices,
                               independent_cap, max_uses, norm_res, sub_res)


def solve(scenario, mode="temporal"):
    """Return max impedance under independent/co_usable/temporal/opponent/resolved."""
    actions = {a["id"]: a for a in scenario["actions"]}
    ids = tuple(sorted(actions))
    init_res = norm_res(scenario.get("initial_resources"))
    init_events = tuple(sorted((k, int(v))
                              for k, v in (scenario.get("events") or {}).items()
                              if v))
    init_targets = tuple(sorted((k, int(v))
                               for k, v in (scenario.get("targets") or {}).items()
                               if v))
    use_events = mode in ("opponent", "resolved")
    honor_targets = mode in ("opponent", "resolved")
    honor_destroy = mode in ("temporal", "opponent", "resolved")
    honor_order = mode in ("temporal", "opponent", "resolved")
    count_only_resolved = mode == "resolved"

    if mode == "independent":
        total, seq = 0, []
        for aid in ids:
            a = actions[aid]
            if a.get("impedance"):
                u = independent_cap(a, dict(init_res))
                total += u
                seq += [aid] * u
        return {"mode": mode, "max_impedance": total, "sequence": seq,
                "used_counts": {aid: seq.count(aid) for aid in ids
                                if seq.count(aid)}, "resolved": total}

    @lru_cache(maxsize=None)
    def dfs(used, res, events, disabled, groups, targets):
        best, best_seq = 0, ()
        used_total = sum(used)
        for ai, aid in enumerate(ids):
            a = actions[aid]
            if aid in disabled:
                continue
            if honor_order and a.get("must_be_first") and used_total > 0:
                continue
            if honor_order and any(actions[p].get("must_be_first")
                                   and used[ids.index(p)] == 0
                                   for p in ids if p != aid):
                continue
            if honor_order and any(p not in actions
                                   or used[ids.index(p)] == 0
                                   for p in a.get("prereq", ())):
                continue
            mu = max_uses(a)
            if mu is not None and used[ai] >= mu:
                continue
            if mu is None and used[ai] >= 20:
                continue
            need = norm_res(a.get("requires_resources"))
            if any(dict(res).get(k, 0) < v for k, v in need):
                continue
            new_res = sub_res(res, norm_res(a.get("costs")))
            if new_res is None:
                continue
            grp = a.get("group")
            new_groups = groups
            if grp:
                lim = int(a.get("group_limit", 1))
                gd = dict(groups)
                if gd.get(grp, 0) >= lim:
                    continue
                gd[grp] = gd.get(grp, 0) + 1
                new_groups = tuple(sorted(gd.items()))
            choices = event_choices(a, dict(events)) if use_events else [None]
            if use_events and not choices:
                continue
            tneed = norm_res(a.get("targets"))
            if honor_targets and any(dict(targets).get(k, 0) < v
                                     for k, v in tneed):
                continue
            for ev in choices:
                ev2 = events
                if use_events and ev is not None:
                    ev2 = consume_event(dict(events), ev)
                    if ev2 is None:
                        continue
                tg2 = targets
                if honor_targets and tneed:
                    if a.get("targets_all"):
                        tg2 = tuple((k, 0) for k, _ in targets)
                    else:
                        d = dict(targets)
                        for k, v in tneed:
                            d[k] -= v
                            if d[k] <= 0:
                                d.pop(k, None)
                        tg2 = tuple(sorted(d.items()))
                success = bool(a.get("success", True))
                if count_only_resolved:
                    gain = 1 if (a.get("impedance") and success) else 0
                else:
                    gain = 1 if a.get("impedance") else 0
                nr = add_res(new_res, norm_res(a.get("grants"))
                             if success else ())
                ne = ev2
                if success and a.get("provides_events"):
                    d = dict(ev2)
                    for e in a["provides_events"]:
                        d[e] = d.get(e, 0) + 1
                    ne = tuple(sorted(d.items()))
                nd = disabled
                if honor_destroy and success:
                    dis = set(disabled)
                    dis.update(a.get("destroys") or ())
                    dis.update(a.get("disables") or ())
                    nd = frozenset(dis)
                nu = list(used)
                nu[ai] += 1
                sub, seq = dfs(tuple(nu), nr, ne, nd, new_groups, tg2)
                if gain + sub > best:
                    best = gain + sub
                    best_seq = (aid,) + seq
        return best, best_seq

    val, seq = dfs(tuple(0 for _ in ids), init_res, init_events,
                   frozenset(), (), init_targets)
    return {"mode": mode, "max_impedance": val, "sequence": list(seq),
            "used_counts": {aid: seq.count(aid) for aid in ids
                            if seq.count(aid)},
            "resolved": val if mode == "resolved" else None}


def all_metrics(scenario):
    return {
        "independent_effect_units": sum(
            1 for a in scenario["actions"] if a.get("impedance")),
        "independent_uses_upper": solve(scenario, "independent")["max_impedance"],
        "co_usable": solve(scenario, "co_usable"),
        "temporal": solve(scenario, "temporal"),
        "opponent_realized": solve(scenario, "opponent"),
        "resolved": solve(scenario, "resolved"),
    }
