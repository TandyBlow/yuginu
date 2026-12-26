"""Budgeted forward search with symbolic hand demands and route extraction."""
import time

from . import capabilities as CAP, forward as FW, semantics as SM, state as ST
from .search_route import (core_relevance, narrate, route_record, route_sig,
                           _step_view)


DEFAULT_OPTS = {
    "allow_extra": True, "allow_external": False, "allow_generic_slots": True,
    "allow_new_slots": True, "max_opening": 2, "search_cap": 10,
    "target_cap": 8, "dump_cap": 6, "summon_cap": 6,
    "fusion_target_cap": 20, "fusion_result_cap": 32, "combo_cap": 4,
    "extra_link_cap": 40,
}


def make_state(target, extra_generic=()):
    st = ST.new_state()
    ST.add_slot(st, cid=int(target), role="target",
                reason="目标卡「%s」" % SM.brief(target)["name"])
    for flt in extra_generic:
        ST.add_slot(st, cid=None, flt=flt or {}, role="extra_opening",
                    reason="额外手卡（由后续需求约束）")
    return st


def make_state(target, extra_generic=()):
    st = ST.new_state()
    ST.add_slot(st, cid=int(target), role="target",
                reason="目标卡「%s」" % SM.brief(target)["name"])
    for flt in extra_generic:
        ST.add_slot(st, cid=None, flt=flt or {}, role="extra_opening",
                    reason="额外手卡（由后续需求约束）")
    return st


def run_search(pool, target, opts=None, beam=70, max_depth=10, time_limit=60.0,
               experiment="", extra_generic=(), max_routes=60):
    base_opts = dict(DEFAULT_OPTS)
    base_opts.update(opts or {})
    opts = base_opts
    orig_match = ST.match_entity
    if opts.get("strict_symbolic_match"):
        def _strict(ent, flt, exclude=()):
            ef = ent.get("filter") or {}
            if not flt:
                return True
            if not ef:
                return False
            return orig_match(ent, flt, exclude)
        ST.match_entity = _strict
    t0 = time.time()
    st0 = make_state(target, extra_generic=extra_generic)
    for c in opts.get("extra_opening_cids") or ():
        ST.add_slot(st0, cid=int(c), role="provider_seed",
                    reason="后向推导提供的候选起手组件")
    frontier = [st0]
    seen = {ST.canonical_key(st0)}
    stats = {"expanded": 0, "visited": 1, "dedup_merges": 0,
             "pruned_beam": 0, "levels": [], "stop_reason": "depth",
             "seconds": 0.0}
    saved = {}
    for depth in range(max_depth + 1):
        if time.time() - t0 > time_limit:
            stats["stop_reason"] = "time_budget"
            break
        cand = []
        t_level = time.time()
        for st in frontier:
            if time.time() - t0 > time_limit:
                break
            moves = FW.expand(st, pool, opts)
            stats["expanded"] += 1
            for mv in moves:
                if time.time() - t0 > time_limit:
                    break
                for ns in FW.apply_move(st, pool, mv, opts):
                    k = ST.canonical_key(ns)
                    if k in seen:
                        stats["dedup_merges"] += 1
                        continue
                    seen.add(k)
                    stats["visited"] += 1
                    cand.append(ns)
        if not cand:
            stats["stop_reason"] = "exhausted"
            break
        cand.sort(key=lambda s: -CAP.state_score(pool, s))
        kept, sigs, kept_ids = [], set(), set()
        core_sorted = sorted(cand, key=lambda s: (
            -core_relevance(pool, s, target)[0], -CAP.state_score(pool, s)))
        core_half = max(1, beam // 2)
        for s in core_sorted[:core_half]:
            kept.append(s)
            kept_ids.add(id(s))
            sigs.add(CAP.capability_signature(pool, s))
        for s in cand:
            if len(kept) >= beam:
                break
            if id(s) in kept_ids:
                continue
            kept.append(s)
            kept_ids.add(id(s))
            sigs.add(CAP.capability_signature(pool, s))
        for s in cand:
            if len(kept) >= beam + min(beam, 30):
                break
            if id(s) in kept_ids:
                continue
            sg = CAP.capability_signature(pool, s)
            y = CAP.route_yield(s, CAP.capabilities(pool, s))
            if sg not in sigs and y["tier"] >= 2:
                kept.append(s)
                kept_ids.add(id(s))
                sigs.add(sg)
        stats["pruned_beam"] += max(0, len(cand) - len(kept))
        by_term = {}
        for s in cand:
            tsig = (tuple(sorted(s["field"])),
                    tuple(sorted(s["extra_req"])),
                    tuple(sorted((str(x.get("cid")), str(x.get("filter")))
                                 for x in s["opening"])))
            if tsig not in by_term:
                by_term[tsig] = s
        pick = list(by_term.values())
        pick.sort(key=lambda s: (-core_relevance(pool, s, target)[0],
                                 -CAP.state_score(pool, s)))
        pick = pick[:120] + cand[:50]
        for s in pick:
            rs = route_sig(s)
            if rs and rs not in saved:
                saved[rs] = s
        if saved and "first_route_depth" not in stats:
            stats["first_route_depth"] = depth + 1
            stats["first_route_seconds"] = round(time.time() - t0, 2)
        stats["levels"].append({
            "depth": depth + 1, "children": len(cand), "kept": len(kept),
            "visited_total": stats["visited"],
            "level_seconds": round(time.time() - t_level, 3),
            "new_cap_signatures": len({
                CAP.capability_signature(pool, s) for s in kept}),
            "score_max": round(CAP.state_score(pool, cand[0]), 2) if cand else 0})
        frontier = kept
    stats["seconds"] = round(time.time() - t0, 2)
    routes = []
    for rs, st in saved.items():
        caps = CAP.capabilities(pool, st)
        y = CAP.route_yield(st, caps)
        if y["tier"] <= 0:
            continue
        routes.append(route_record(pool, st, target, experiment=experiment,
                                   extra={"stats_depth": st.get("depth", 0)}))
    routes.sort(key=lambda r: (-r["yield"]["tier"], -r["core_relevance"],
                               -r["depth"], -r["score"], r["route_id"]))
    diverse, term_counts = [], {}
    for r in routes:
        k = (tuple(sorted(r["final_zones"]["field"])),
             tuple(sorted(r["capabilities"]["field"] and
                          [x["cid"] for x in r["capabilities"]["field"]])),
             tuple(sorted(r["extra_req"])),
             tuple(sorted((str(x.get("card")), str(x.get("filter")),
                           str(x.get("role")))
                          for x in (r.get("opening_requirements") or ()))))
        if term_counts.get(k, 0) >= 3:
            continue
        term_counts[k] = term_counts.get(k, 0) + 1
        diverse.append(r)
        if len(diverse) >= max_routes:
            break
    routes = diverse
    ST.match_entity = orig_match
    return {"experiment": experiment, "target": int(target),
            "search_opts": {k: v for k, v in opts.items()
                            if k != "extra_pool"},
            "stats": stats, "n_routes": len(routes), "routes": routes,
            "budget_stopped": stats["stop_reason"] == "time_budget"}
