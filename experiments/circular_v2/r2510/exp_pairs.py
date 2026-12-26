"""P11-E pair analysis helpers for combo experiments."""
from experiments.circular_v2.r251 import cards as C

from . import capabilities as CAP, engine_verify as EV, state as ST


def _single_state_yield(pool, cid):
    st = ST.new_state()
    ST.add_slot(st, cid=int(cid), role="single")
    caps = CAP.capabilities(pool, st)
    return {"tier": CAP.route_yield(st, caps)["tier"],
            "field": caps.get("field"), "hand_count": caps.get("hand_count"),
            "hand_actions": caps.get("hand")}


def _second_info(pool, req, route):
    card = req.get("card")
    flt = req.get("filter") or {}
    examples = []
    if card is not None:
        examples = [int(card)]
    else:
        for k in (route.get("deck_req") or {}):
            if pool.matches(int(k), flt) and int(k) not in examples:
                examples.append(int(k))
        for c in pool.query(flt, zone="DECK", cap=40):
            if int(c) not in examples:
                examples.append(int(c))
            if len(examples) >= 5:
                break
    return {"card": int(card) if card is not None else None,
            "filter": flt, "filter_desc": req.get("filter_desc"),
            "role": req.get("role"), "examples": examples[:5],
            "example_names": [C.name(c) for c in examples[:5]]}


def _searched_card(route):
    for st in route.get("steps") or ():
        if st.get("search"):
            for c in st["search"]:
                if c is not None:
                    return int(c)
    return None


def _swap_first_two(route):
    ev = route.get("engine_verify") or {}
    vs = ev.get("variants") or []
    if not vs or not vs[0].get("ok"):
        return {"tested": False, "reason": "no_verified_binding"}
    b = vs[0].get("binding") or {}
    steps = list(vs[0].get("engine_steps") or [])
    if len(steps) < 2:
        return {"tested": False, "reason": "fewer_than_2_steps"}
    swapped = [steps[1], steps[0]] + steps[2:]
    deck = {"main": b.get("main"), "extra": b.get("extra")}
    checks = EV.final_checks(route)
    r = EV.run_once(deck, b.get("hand"), swapped, checks,
                    option_mode=ev.get("option_mode_used") or "first")
    return {"tested": True, "ok": bool(r["ok"]),
            "mismatch": r.get("mismatch"), "checks": r.get("checks"),
            "note": "仅交换原计划前两步，不代表其他合法顺序"}


def pair_analysis(pool, target, routes):
    pairs, seen, searched = [], {}, {}
    for r in routes:
        reqs = r.get("opening_requirements") or []
        if len(reqs) < 2:
            continue
        second = _second_info(pool, reqs[1], r)
        sc = _searched_card(r)
        key = (second["card"], str(second["filter"]), sc)
        if key in seen:
            rec = seen[key]
            rec["route_ids"].append(r["route_id"])
            rec["verified"] = rec["verified"] or bool(
                (r.get("engine_verify") or {}).get("ok"))
            continue
        if sc is not None:
            sp = searched.setdefault(sc, {
                "cid": sc, "name": C.name(sc), "route_ids": [],
                "verified": False})
            sp["route_ids"].append(r["route_id"])
            sp["verified"] = sp["verified"] or bool(
                (r.get("engine_verify") or {}).get("ok"))
        ex = second["examples"][0] if second["examples"] else None
        bstate = _single_state_yield(pool, ex) if ex else {"tier": 0}
        rec = {
            "key": list(key), "route_id": r["route_id"],
            "route_ids": [r["route_id"]],
            "verified": bool((r.get("engine_verify") or {}).get("ok")),
            "opening_second": second,
            "searched_card": {"cid": sc, "name": C.name(sc) if sc else None},
            "single_target": _single_state_yield(pool, target),
            "single_second": bstate,
            "joint": {"yield_tier": r["yield"]["tier"],
                      "yield_reasons": r["yield"].get("reasons"),
                      "final_zones": r["final_zones"], "depth": r["depth"]},
            "joint_exceeds_singles": bool(
                r["yield"]["tier"] > max(0, bstate.get("tier", 0))),
            "swapped_order": _swap_first_two(r),
        }
        seen[key] = rec
        pairs.append(rec)
        if len(pairs) >= 8:
            break
    return {"experiment": "E_pairs", "pairs": pairs,
            "searched_pairs": list(searched.values()),
            "notes": ["起手第二张为 filter 槽位时，单卡 B 用满足 filter 的示例卡建模",
                      "joint_exceeds_singles 比较联合终场层数与 B 单独层数",
                      "联合但不转移资源等价于各自单独能力上界，见 single_*"]}
