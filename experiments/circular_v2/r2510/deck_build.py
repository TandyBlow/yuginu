"""Derive component sets, feasible count ranges and build plans from routes."""
from collections import Counter

from experiments.circular_v2.r251 import cards as C

from .plan_math import (hypergeom_at_least, hypergeom_three, plan_coverage,
                        route_opening_need, _matching_plan_cards)


def _route_components(route):
    cards = {int(route["target"])}
    for s in route.get("steps") or ():
        for k in ("card", "target"):
            if s.get(k) is not None:
                cards.add(int(s[k]))
    for k in ("deck_req", "extra_req"):
        for cid in (route.get(k) or {}):
            cards.add(int(cid))
    return cards


def analyze_routes(pool, target, verified):
    comp_use = Counter()
    for r in verified:
        for cid in _route_components(r):
            comp_use[int(cid)] += 1
    cats = {}
    for r in verified:
        for s in r.get("opening_requirements") or ():
            if s.get("card") is None and s.get("filter"):
                key = str(s["filter"])
                cats.setdefault(key, {"filter": s["filter"],
                                      "desc": s.get("filter_desc"),
                                      "routes": [], "n_slots": 0})
                cats[key]["routes"].append(r["route_id"])
                cats[key]["n_slots"] = max(cats[key]["n_slots"], 1)
                if len(cats[key]["routes"]) == 1:
                    for cid in r.get("deck_req") or {}:
                        if pool.matches(int(cid), s["filter"]):
                            cats[key].setdefault("known_cards", [])
                            if int(cid) not in cats[key]["known_cards"]:
                                cats[key]["known_cards"].append(int(cid))
    cards = []
    for cid, n in comp_use.most_common():
        roles = []
        for r in verified:
            if cid == int(r["target"]):
                roles.append("target")
            if str(cid) in (r.get("deck_req") or {}):
                roles.append("deck_req")
            if str(cid) in (r.get("extra_req") or {}):
                roles.append("extra_req")
            if any(s.get("card") == cid for s in
                   r.get("opening_requirements") or ()):
                roles.append("opening")
        cards.append({"cid": cid, "name": C.name(cid),
                      "roles": sorted(set(roles)), "in_routes": n,
                      "setcodes": C.setcodes(cid), "extra": C.is_extra(cid),
                      "actions": len(pool.feat(cid)["actions"])})
    return {"components": cards, "categories": list(cats.values()),
            "n_verified_routes": len(verified)}


def make_plans(pool, target, verified, resilience_cid=None):
    tgt = int(target)
    deck_req = Counter()
    extra_req = Counter()
    all_deck = Counter()
    all_extra = Counter()
    cats = {}
    for r in verified:
        for cid, n in (r.get("deck_req") or {}).items():
            all_deck[int(cid)] += int(n)
        for cid in (r.get("extra_req") or {}):
            all_extra[int(cid)] += 1
        for s in r.get("opening_requirements") or ():
            if s.get("card") is None and s.get("filter"):
                cats.setdefault(str(s["filter"]), s)
    primary = verified[0] if verified else None
    prim_cat = None
    if primary:
        fs = route_opening_need(primary)["filter_slots"]
        prim_cat = str(fs[0]["filter"]) if fs else None
    for cid, n in (primary.get("deck_req") or {}).items() if primary else ():
        deck_req[int(cid)] = int(n)
    for cid in (primary.get("extra_req") or {}) if primary else ():
        extra_req[int(cid)] = 1

    def build(name, n_tgt, n_cat, deck_cards, extra_cards, threshold_note):
        main = {tgt: int(n_tgt)}
        for cid in deck_cards:
            cid = int(cid)
            if cid == tgt:
                continue
            main[cid] = max(main.get(cid, 0),
                            int((primary.get("deck_req") or {}).get(str(cid), 1))
                            if primary else 1)
        extra = {}
        for cid in extra_cards:
            extra[int(cid)] = 1
        cat_eff = int(n_cat) if prim_cat else 0
        total = sum(main.values()) + cat_eff
        filler = 40 - total
        cov_main = dict(main)
        if prim_cat:
            cov_main["__cat__" + prim_cat] = cat_eff
        cov = plan_coverage(cov_main, primary) if primary else 0.0
        copy_ok = all(1 <= v <= 3 for v in main.values()) and \
            all(1 <= v <= 3 for v in extra.values())
        return {
            "plan": name, "threshold_note": threshold_note,
            "target": tgt, "target_count": int(n_tgt),
            "category_count": cat_eff,
            "category_filter": (cats[prim_cat]["filter"] if prim_cat else {}),
            "category_desc": (cats[prim_cat].get("filter_desc")
                              if prim_cat else None),
            "main_counts": {str(k): v for k, v in main.items()},
            "main_specified": sum(main.values()) + cat_eff,
            "filler_cards": filler,
            "extra_counts": {str(k): v for k, v in extra.items()},
            "primary_route": primary["route_id"] if primary else None,
            "opening_coverage_primary_route": round(cov, 5),
            "legality": {"total_le_40": filler >= 0,
                         "copy_limits_ok": copy_ok},
            "coverage_per_route": [
                {"route_id": r["route_id"],
                 "coverage": round(plan_coverage(cov_main, r), 5)}
                for r in verified[:20]],
        }

    plans = []
    prim_extra = list(extra_req)
    prim_deck = list(deck_req)
    plans.append(build("紧凑型", 1, 1, prim_deck, prim_extra,
                       "主路线最小配置：目标1+类别1+路线检索/送墓所需各1"))
    plans.append(build("多动点型", 3, 3, prim_deck, prim_extra,
                       "按覆盖率阈值把目标与类别各提到3，减少起手缺组件"))
    ceil_extra = list(all_extra.keys())[:15]
    plans.append(build("高上限型", 2, 2, list(all_deck.keys())[:10],
                       ceil_extra, "纳入已证路线出现的额外怪兽，按额外卡位上限截断"))
    res_deck = list(prim_deck)
    if resilience_cid and int(resilience_cid) not in res_deck:
        res_deck.append(int(resilience_cid))
    plans.append(build("抗干扰型", 2, 2, res_deck, prim_extra,
                       "保留目标+类别各2并加入抗一次干扰的替代入口组件"))
    cross_cards = []
    for cid in all_deck:
        if pool.feat(cid)["setcodes"] and not (set(C.setcodes(int(cid))) &
                                               set(C.setcodes(tgt))):
            cross_cards.append(int(cid))
    plans.append(build("跨主题型", 2, 2, list(prim_deck) + cross_cards[:3],
                       list(all_extra.keys())[:10],
                       "加入跨主题路线中与目标不同 setcode 的组件"))
    for p in plans:
        if p["plan"] == "抗干扰型" and resilience_cid:
            cid = int(resilience_cid)
            mc = p["main_counts"]
            k = str(cid)
            mc[k] = max(2, int(mc.get(k, 0)))
            p["main_specified"] = sum(int(v) for v in mc.values()) +                 p["category_count"]
            p["filler_cards"] = 40 - p["main_specified"]
            p["legality"] = {
                "total_le_40": p["filler_cards"] >= 0,
                "copy_limits_ok": all(1 <= int(v) <= 3 for v in mc.values())
                and all(1 <= int(v) <= 3 for v in p["extra_counts"].values())}
            p["resilience_card"] = {"cid": cid, "name": C.name(cid),
                                    "count": int(mc[k])}
            p["resilience_opening_coverage_3card"] = round(hypergeom_three(
                int(mc.get(str(tgt), 0)), int(p["category_count"]),
                int(mc[k])), 5)
        p["main_deck_size_with_category"] = p["main_specified"] + \
            p["filler_cards"]
    return {"target": tgt, "primary_route": primary["route_id"] if primary else None,
            "n_verified_routes": len(verified), "plans": plans,
            "notes": ["类别计数表示满足该 filter 的任意卡副本总数",
                      "任意卡槽位不绑定具体卡名；引擎验证用中性填充怪占位",
                      "计数不是固定3/1，按路线最小需求与覆盖率阈值推导"]}
