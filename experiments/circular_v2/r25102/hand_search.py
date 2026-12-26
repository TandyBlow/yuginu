"""Full-hand reachability solver over concrete five-card hands.

State = abstract zone state from r2510 formal core, seeded with concrete hand
cards and bounded by the concrete deck's copy counts. Every reachable state
is a legal stopping point (terminal candidate).
"""
import time
from collections import defaultdict

from experiments.circular_v2.r2510 import state as ST

from experiments.circular_v2.r25102 import capabilities as CAP
from experiments.circular_v2.r25102 import decks as DK
from experiments.circular_v2.r25102 import hand_patch as HP
from experiments.circular_v2.r25102 import hand_state as HS
from experiments.circular_v2.r25102 import paths as P
from experiments.circular_v2.r25102 import record as REC


def step_matches(spec, step):
    op = spec.get("op")
    if op in ("activate", "trigger"):
        if spec.get("card") is not None and int(spec["card"]) != int(
                step.get("card") or 0):
            return False
        if spec.get("effect") is not None and spec.get("effect") != \
                step.get("effect"):
            return False
        for k in ("search", "discard", "targets", "materials"):
            if spec.get(k) is not None:
                want = {int(x) for x in spec[k] if x is not None}
                got = {int(x) for x in (step.get(k) or ()) if x is not None}
                if want and not want.issubset(got):
                    return False
        if spec.get("target") is not None and int(spec["target"]) != int(
                step.get("target") or 0):
            return False
        return True
    if op == "normal_summon":
        return step.get("op") == "normal_summon" and int(
            step.get("card") or 0) == int(spec.get("card") or 0)
    if op and op.endswith("_summon"):
        if step.get("op") != op or int(step.get("target") or 0) != int(
                spec.get("target") or 0):
            return False
        want = {int(c) for c in (spec.get("materials") or ()) if c is not None}
        got = {int(c) for c in (step.get("materials") or ()) if c is not None}
        return want.issubset(got)
    return step.get("op") == op


def move_head_matches(spec, mv):
    tag = mv[0]
    op = spec.get("op")
    if tag == "normal":
        return op == "normal_summon" and int(mv[1]) == int(spec.get("card") or 0)
    if tag == "extra":
        return bool(op and op.endswith("_summon") and mv[1] == op[:-7] and
                    int(mv[2]) == int(spec.get("target") or 0))
    if tag == "action":
        act = mv[2]
        return (op in ("activate", "trigger") and
                (spec.get("card") is None or int(mv[1]) == int(spec["card"])) and
                (spec.get("effect") is None or act.get("eid") == spec["effect"]))
    if tag == "trigger":
        act = mv[3]
        return (op == "trigger" and
                (spec.get("card") is None or int(mv[2]) == int(spec["card"])) and
                (spec.get("effect") is None or act.get("eid") == spec["effect"]))
    if tag == "skip_trigger":
        return op == "skip_trigger"
    return True


def _aggregate(states, hand0):
    ever_used = set()
    zones_union = {z: set() for z in ST.ZONES}
    ops = {}
    normal_unused = 0
    max_field = max_hand = max_grave = 0
    locks = set()
    first_steps = {}
    role_sets = {}
    for st in states:
        steps = st.get("steps") or []
        if steps:
            fs = steps[0]
            fk = "%s:%s:%s" % (fs.get("op"), fs.get("card"),
                               fs.get("effect"))
            first_steps[fk] = first_steps.get(fk, 0) + 1
        seen = set()
        for s in steps:
            op = s.get("op")
            card = s.get("card")
            if op == "normal_summon" and card is not None:
                seen.add(("normal_summon", int(card)))
            if op in ("activate", "trigger") and card is not None:
                seen.add((op, int(card)))
            for k in ("search", "discard", "materials", "targets"):
                for c in s.get(k) or ():
                    if c is not None:
                        seen.add((k, int(c)))
            for c in s.get("costs") or ():
                if c.get("cid") is not None:
                    seen.add(("cost", int(c["cid"])))
        for role, cid in seen:
            row = role_sets.setdefault(str(cid), {})
            row[role] = row.get(role, 0) + 1
        if not st["normal_used"]:
            normal_unused += 1
        for z in ST.ZONES:
            zones_union[z] |= set(int(c) for c, n in st[z].items() if int(n) > 0)
        max_field = max(max_field, sum(int(v) for v in st["field"].values()))
        max_hand = max(max_hand, sum(int(v) for v in st["hand"].values()))
        max_grave = max(max_grave, sum(int(v) for v in st["grave"].values()))
        for lk in st.get("locks") or ():
            locks.add(str(lk.get("kind")))
        for s in st.get("steps") or ():
            ops[s.get("op")] = ops.get(s.get("op"), 0) + 1
            for k in ("card", "target"):
                if s.get(k) is not None:
                    ever_used.add(int(s[k]))
            for k in ("search", "discard", "materials", "targets"):
                for c in s.get(k) or ():
                    if c is not None:
                        ever_used.add(int(c))
            for c in s.get("costs") or ():
                if c.get("cid") is not None:
                    ever_used.add(int(c["cid"]))
    return {
        "n_states": len(states),
        "ever_used": sorted(ever_used),
        "zones_union": {z: sorted(v) for z, v in zones_union.items()},
        "ops": ops, "normal_unused_states": normal_unused,
        "max_field_count": max_field, "max_hand_count": max_hand,
        "max_grave_count": max_grave, "locks_possible": sorted(locks),
        "first_steps": first_steps, "role_sets": role_sets,
        "hand_cards_used": sorted(c for c in ever_used if c in set(hand0)),
        "hand_cards_never_used": sorted(c for c in set(hand0)
                                        if c not in ever_used),
    }


def _profile_sig(st):
    return (
        tuple(sorted((int(k), int(v)) for k, v in st["field"].items())),
        tuple(sorted((int(k), int(v)) for k, v in st["hand"].items())),
        tuple(sorted((int(k), int(v)) for k, v in st["grave"].items())),
        tuple(sorted((int(k), int(v)) for k, v in st["banished"].items())),
        bool(st["normal_used"]),
        tuple(sorted(str(x.get("kind")) for x in st.get("locks") or ())),
    )


def _route_score(st):
    field_n = sum(int(v) for v in st["field"].values())
    hand_n = sum(int(v) for v in st["hand"].values())
    grave_n = sum(int(v) for v in st["grave"].values())
    return (field_n * 100 + hand_n * 10 + min(grave_n, 9),
            len(st.get("steps") or ()))


def _select_routes(states, route_cap, prefer_terminal=True, scores=None):
    if int(route_cap) <= 0:
        return []
    order = list(states)
    if scores is not None:
        order.sort(key=lambda s: scores.get(id(s), (0, 0)), reverse=True)
    elif prefer_terminal:
        order.sort(key=_route_score, reverse=True)
    chosen, seen_prof, chosen_ids = [], set(), set()
    for st in order:
        if len(chosen) >= route_cap:
            break
        sig = _profile_sig(st)
        if sig in seen_prof:
            continue
        seen_prof.add(sig)
        chosen.append(st)
        chosen_ids.add(id(st))
    if len(chosen) < route_cap:
        for st in states:
            if len(chosen) >= route_cap:
                break
            if id(st) not in chosen_ids:
                chosen.append(st)
                chosen_ids.add(id(st))
    return chosen


def solve_hand(pool, deck, hand, opts=None, max_depth=12, max_expansions=1500,
               time_limit=20.0, max_states=4000, goal=None,
               prefix=None, prefix_at_start=False, route_cap=16,
               experiment="", compute_capabilities="routes", target=None,
               initial_state=None, return_states=False,
               keep_state_summaries=False):
    HP.install()
    view = HP.make_view(pool, deck)
    o = HP.hand_opts(deck, hand, **(opts or {}))
    st0 = initial_state or HS.init_state(deck, hand)
    t0 = time.time()
    frontier = [st0]
    seen = {(HS.state_key(st0), 0)}
    dom_index = defaultdict(list)
    all_states = [st0]
    progress = {id(st0): 0}
    goal_states = []
    stats = {"expanded": 0, "visited": 1, "dedup_merges": 0,
             "dominated_prunes": 0, "frontier_prunes": 0, "levels": [],
             "budget": {"max_depth": max_depth,
                        "max_expansions": max_expansions,
                        "max_states": max_states, "time_limit": time_limit}}
    stop = "depth"
    plen = len(prefix or ())
    for depth in range(int(max_depth) + 1):
        if time.time() - t0 > time_limit:
            stop = "time_budget"
            break
        if stats["expanded"] >= max_expansions:
            stop = "expansion_budget"
            break
        t_level = time.time()
        cand = []
        for st in frontier:
            if time.time() - t0 > time_limit or \
                    stats["expanded"] >= max_expansions:
                break
            p = progress.get(id(st), 0)
            moves = HP.hand_expand(st, view, o)
            if prefix and prefix_at_start and depth < plen:
                moves = [mv for mv in moves
                         if move_head_matches(prefix[depth], mv)]
            stats["expanded"] += 1
            for mv in moves:
                for ns in HP.hand_apply(st, view, mv, o):
                    p2 = p
                    if prefix and p2 < plen and ns.get("steps") and \
                            step_matches(prefix[p2], ns["steps"][-1]):
                        p2 += 1
                    if prefix_at_start and depth < plen and p2 <= p:
                        continue
                    k = (HS.state_key(ns), p2)
                    if k in seen and not o.get("disable_merge"):
                        stats["dedup_merges"] += 1
                        continue
                    if not o.get("disable_dominance"):
                        gk = (HS.gameplay_key(ns), p2)
                        if any(HS.dominates(old, ns)
                               for old in dom_index[gk]):
                            stats["dominated_prunes"] += 1
                            continue
                        dom_index[gk].append(ns)
                    seen.add(k)
                    stats["visited"] += 1
                    progress[id(ns)] = p2
                    cand.append(ns)
                    all_states.append(ns)
                    if goal is not None and (not prefix or p2 == plen):
                        if goal(ns, view, o):
                            goal_states.append(ns)
        if not cand:
            stop = "exhausted"
            break
        if len(cand) > max_states:
            stats["frontier_prunes"] += len(cand) - max_states
            cand = cand[:max_states]
        frontier = cand
        stats["levels"].append({
            "depth": depth + 1, "children": len(cand),
            "level_seconds": round(time.time() - t_level, 3),
            "expanded_total": stats["expanded"]})
    stats["seconds"] = round(time.time() - t0, 2)
    stats["stop_reason"] = stop
    prefix_states = [st for st in all_states
                     if progress.get(id(st), 0) == plen]
    if prefix and not prefix_at_start:
        pool_states = prefix_states
    else:
        pool_states = all_states
    qcaps = {}
    if compute_capabilities != "none" or int(route_cap) > 0:
        for st in pool_states:
            qcaps[id(st)] = CAP.quick_capability_set(st, view, o)
    scores = {sid: (len(cs),) + _route_score(st)
              for st in pool_states for sid, cs in
              [(id(st), qcaps.get(id(st), ()))]}
    selected = _select_routes(pool_states, int(route_cap), scores=scores)
    routes = []
    if compute_capabilities != "none":
        for st in selected:
            routes.append(REC.record_route(
                pool, st, hand, deck, o, target=target,
                experiment=experiment, with_terminal=True))
    gscores = {id(st): (len(qcaps.get(id(st), ())),) + _route_score(st)
               for st in goal_states}
    goal_sel = _select_routes(goal_states, int(route_cap),
                              scores=gscores if gscores else None)
    goal_routes = []
    if compute_capabilities != "none":
        for st in goal_sel:
            rec = REC.record_route(pool, st, hand, deck, o, target=target,
                                   experiment=experiment + ":goal",
                                   with_terminal=True)
            goal_routes.append(rec)
    cap_union = set()
    best_units = {}
    state_summaries = []
    if compute_capabilities == "all":
        for st in pool_states:
            cs = CAP.state_capability_set(pool, st, o)
            cap_union |= set(cs)
            if keep_state_summaries:
                state_summaries.append(REC.compact_state(pool, st, o, cs))
        for rec in routes + goal_routes:
            for tag, n in (rec.get("terminal") or {}).get("units", {}).items():
                best_units[tag] = max(best_units.get(tag, 0), int(n))
    else:
        for rec in routes + goal_routes:
            cap_union |= set(rec.get("capability_set") or ())
            for tag, n in (rec.get("terminal") or {}).get("units", {}).items():
                best_units[tag] = max(best_units.get(tag, 0), int(n))
    agg = _aggregate(pool_states, hand)
    status = ("EXHAUSTED_COMPLETE" if stop == "exhausted" and
              stats["frontier_prunes"] == 0 else
              ("DEPTH_BOUNDED" if stop == "depth" else
               "BUDGET_EXHAUSTED"))
    out = {
        "experiment": experiment,
        "hand": [int(c) for c in hand],
        "hand_names": [DK.name_of(c) for c in hand],
        "hand_counts": {str(int(k)): int(v) for k, v in
                        __import__("collections").Counter(hand).items()},
        "deck_id": DK.deck_id(deck),
        "deck_signature": DK.deck_signature(deck),
        "target": int(target) if target is not None else None,
        "opts_summary": {k: (list(v) if isinstance(v, (set, tuple)) else v)
                         for k, v in o.items()
                         if k in ("allow_extra", "no_normal_summon",
                                  "no_extra", "inert_mode", "inert_cids",
                                  "no_emz", "field_cap", "forbid_use",
                                  "forbid_effects", "disable_dominance")},
        "stats": stats, "status": status,
        "n_states": len(pool_states), "n_all_states": len(all_states),
        "prefix": prefix, "prefix_at_start": bool(prefix_at_start),
        "prefix_satisfied_states": len(prefix_states) if prefix else None,
        "goal_met": bool(goal_states), "n_goal_states": len(goal_states),
        "aggregate": agg,
        "capability_union": sorted(cap_union),
        "quick_capability_union": sorted(set().union(*qcaps.values()))
        if qcaps else [],
        "best_units": best_units,
        "routes": routes,
        "goal_routes": goal_routes,
        "goal_route_ids": [r["route_id"] for r in goal_routes],
    }
    if keep_state_summaries:
        out["state_summaries"] = state_summaries
    if return_states:
        out["_states"] = pool_states
    return out


def goal_effect_legal(card_cid, eid):
    def _f(st, pool, opts):
        return any(m.get("tag") in ("action", "trigger") and
                   int(m.get("card") or 0) == int(card_cid) and
                   m.get("effect") == eid
                   for m in CAP.legal_moves(st, pool, opts))
    return _f


def goal_zone_has(zone, cid):
    def _f(st, pool, opts):
        return int(st.get(zone, {}).get(int(cid), 0)) > 0
    return _f


def goal_field_cids(cids):
    def _f(st, pool, opts):
        return all(int(st["field"].get(int(c), 0)) > 0 for c in cids)
    return _f
