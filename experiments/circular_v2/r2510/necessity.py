"""Counterfactual necessity tests per final-build component."""
import copy
import json

from experiments.circular_v2.r251 import cards as C

from . import deck_build as DB, engine_verify as EV, semantics as SM


def _replace_cid(obj, a, b):
    if isinstance(obj, dict):
        return {k: _replace_cid(v, a, b) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_replace_cid(v, a, b) for v in obj]
    if isinstance(obj, int) and obj == int(a):
        return int(b)
    return obj


def _mutate_binding(pool, binding, remove=None, swap=None):
    main = list(binding["main"])
    extra = list(binding["extra"])
    hand = list(binding["hand"])
    filler = next((c for c in binding["fillers_main"]
                   if c not in extra), None)
    if remove is not None:
        remove = int(remove)
        main = [filler if c == remove else c for c in main]
        hand = [filler if c == remove else c for c in hand]
        extra = [c for c in extra if c != remove]
    if swap:
        a, b = int(swap[0]), int(swap[1])
        main = [b if c == a else c for c in main]
        hand = [b if c == a else c for c in hand]
        extra = [b if c == a else c for c in extra]
    return {"main": main, "hand": hand, "extra": extra}


def _steps_swap(steps, swap):
    if not swap:
        return steps
    return _replace_cid(steps, swap[0], swap[1])


def _run(deck, hand, steps, checks, option_mode="first"):
    return EV.run_once({"main": deck["main"], "extra": deck["extra"]},
                       hand, steps, checks, seed=7, option_mode=option_mode)


def _substitutes(pool, route, cid, limit=4):
    cid = int(cid)
    slots = [s for s in route.get("opening_requirements") or ()
             if s.get("card") is None and s.get("filter")]
    out = []
    for s in slots:
        flt = s.get("filter") or {}
        for c in pool.query(flt, zone="DECK"):
            if int(c) == cid:
                continue
            f = pool.feat(c)
            if not f["normal_summonable"]:
                continue
            if c in out:
                continue
            out.append(int(c))
            if len(out) >= limit:
                break
    return out


def analyze_route(pool, route, verified_all, option_mode="first"):
    binding = EV.bind_slots(pool, route, filler_variant=0)
    if not binding.get("ok"):
        return {"route_id": route.get("route_id"), "ok": False,
                "error": binding}
    esteps = EV.steps_to_engine(route, binding)
    checks = EV.final_checks(route)
    base = _run(pool and {"main": binding["main"], "extra": binding["extra"]},
                binding["hand"], esteps, checks, option_mode=option_mode)
    comps = set(int(x) for x in (route.get("deck_req") or {}))
    comps |= set(int(x) for x in (route.get("extra_req") or {}))
    comps.add(int(route["target"]))
    for s in route.get("opening_requirements") or ():
        if s.get("card") is not None:
            comps.add(int(s["card"]))
    other_routes = [r["route_id"] for r in verified_all
                    if r["route_id"] != route["route_id"]]
    rows = []
    for cid in sorted(comps):
        mut = _mutate_binding(pool, binding, remove=cid)
        r_rm = _run(mut, mut["hand"], esteps, checks,
                    option_mode=option_mode)
        used_in_other = [
            r["route_id"] for r in verified_all
            if r["route_id"] != route["route_id"] and (
                cid in set(int(x) for x in (r.get("deck_req") or {})) or
                cid in set(int(x) for x in (r.get("extra_req") or {})) or
                cid == int(r["target"]) or
                any(s.get("card") == cid for s in
                    r.get("opening_requirements") or ()))]
        sub_results = []
        for sub in _substitutes(pool, route, cid):
            mut2 = _mutate_binding(pool, binding, swap=(cid, sub))
            st2 = _steps_swap(esteps, (cid, sub))
            r_sub = _run(mut2, mut2["hand"], st2, checks,
                         option_mode=option_mode)
            sub_results.append({"substitute": sub, "name": C.name(sub),
                                "ok": bool(r_sub["ok"]),
                                "mismatch": r_sub.get("mismatch")})
            if r_sub["ok"]:
                break
        sub_ok = next((x for x in sub_results if x["ok"]), None)
        others = [r for r in verified_all
                  if r["route_id"] != route["route_id"]]
        not_using = [r["route_id"] for r in others
                     if r["route_id"] not in used_in_other]
        if sub_ok is not None:
            cls = "substitutable"
        elif not r_rm["ok"]:
            cls = "multi_route" if not_using else "necessary"
        elif not_using:
            cls = "multi_route"
        elif cid in (route.get("extra_req") or {}):
            cls = "ceiling_or_extra"
        else:
            cls = "stability"
        roles = []
        if cid == int(route["target"]):
            roles.append("target")
        if str(cid) in (route.get("deck_req") or {}):
            roles.append("deck")
        if str(cid) in (route.get("extra_req") or {}):
            roles.append("extra")
        if any(s.get("card") == cid for s in
               route.get("opening_requirements") or ()):
            roles.append("opening")
        rows.append({
            "cid": cid, "name": C.name(cid),
            "roles": roles,
            "remove_test": {"ok": bool(r_rm["ok"]),
                            "executed": r_rm.get("executed"),
                            "mismatch": r_rm.get("mismatch"),
                            "checks": r_rm.get("checks")},
            "substitute_tests": sub_results,
            "used_by_other_routes": used_in_other,
            "classification": cls,
            "tested": "remove_from_build+vanilla_substitute",
        })
    return {"route_id": route["route_id"], "base_ok": bool(base["ok"]),
            "opening_bindings": binding["bindings"],
            "components": rows}


def run(pool, verified_routes, primary=None, max_routes=3):
    primary = primary or verified_routes[0]
    out = {"primary": primary["route_id"], "routes": [],
           "method_notes": [
               "remove_from_build: 用中性填充怪替换该卡的全部主卡组/手卡副本，额外卡组直接移除",
               "substitute: 仅对类别槽位/普通召唤光属恶魔族的同类替代卡做引擎替换验证",
               "pool ban 与 disable-effect 未逐一做全池搜索；以移除+白板替代作为反事实证据",
               "未被任何已证路线使用的卡不会进入最终推荐构筑"]}
    for r in verified_routes[:max_routes]:
        out["routes"].append(analyze_route(pool, r, verified_routes))
    prim_rows = out["routes"][0]["components"] if out["routes"] else []
    out["summary"] = {c: sum(1 for x in prim_rows if x["classification"] == c)
                      for c in ("necessary", "substitutable", "multi_route",
                                "ceiling_or_extra", "stability")}
    out["primary_components"] = prim_rows
    return out
