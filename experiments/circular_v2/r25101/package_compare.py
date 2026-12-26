"""P11: deck-component utility and non-dominated component plans."""
import json

from experiments.circular_v2.r25101 import paths as P
from experiments.circular_v2.r25101 import route_model as RO
from experiments.circular_v2.r25101.package_data import _copies_utility

COMPONENTS = [
    (98567237, "刻魔的咏圣", "starter/search"),
    (96576187, "光道恶魔 魏丝", "normal body/cost"),
    (97651498, "魔轰神 路里", "discard self-special body"),
    (28803166, "红泪之魔 落泪", "summon trigger/dump"),
    (60764609, "刻印群魔的刻魔锻冶师", "GY self-summon/cost"),
    (19000848, "夜明之光 布幽", "GY search 天国之乱"),
    (71593652, "天国之乱", "fusion spell/grind"),
    (28143384, "大气吸收者", "fusion endpoint/dump"),
    (49867899, "刻魔的大圣棺", "fusion engine/link"),
    (2463794, "刻魔的镇魂棺", "link summon engine/GY equip"),
    (46640168, "刻魔 落泪之日", "extra fusion unlock"),
]


def _load(name):
    p = P.OUT / name
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


def _route_component_map():
    path = P.R2510_OUT / "verified_routes.json"
    if not path.exists():
        return {}, {}
    routes = json.loads(path.read_text(encoding="utf-8"))
    lp = P.OUT / "lurrie_route.json"
    if lp.exists():
        try:
            lr = json.loads(lp.read_text(encoding="utf-8"))
            routes = routes + ([lr] if isinstance(lr, dict) else lr)
        except Exception:
            pass
    main_roles, extra_roles = {}, {}
    for r in routes:
        for s in r.get("steps") or ():
            for c in s.get("search") or ():
                if c is not None:
                    main_roles.setdefault(int(c), set()).add("searched")
            if s.get("op") == "normal_summon":
                main_roles.setdefault(int(s.get("card") or 0), set()).add(
                    "normal_summon")
            for c in s.get("materials") or ():
                if c is not None:
                    main_roles.setdefault(int(c), set()).add("material")
            for c in s.get("costs") or ():
                if c.get("cid") is not None:
                    main_roles.setdefault(int(c["cid"]), set()).add("cost")
        for c in (r.get("deck_req") or {}):
            main_roles.setdefault(int(c), set()).add("deck_req")
        for c in (r.get("extra_req") or {}):
            extra_roles.setdefault(int(c), set()).add("extra_req")
    return main_roles, extra_roles




def _plan_counts(main, extra):
    mc = sum(x["count"] for x in main)
    ec = sum(x["count"] for x in extra)
    return mc + ec, 40 - mc


def component_plans(route_opt_doc, endpoint_orig, endpoint_lur):
    plans = []
    base = [
        {"cid": 98567237, "name": "刻魔的咏圣", "count": 1, "role": "starter"},
        {"cid": 97651498, "name": "魔轰神 路里", "count": 1,
         "role": "discard_body"},
        {"cid": 28803166, "name": "红泪之魔 落泪", "count": 1,
         "role": "summon"},
        {"cid": 60764609, "name": "刻印群魔的刻魔锻冶师", "count": 1,
         "role": "gy_summon"},
        {"cid": 19000848, "name": "夜明之光 布幽", "count": 1,
         "role": "gy_search"},
        {"cid": 71593652, "name": "天国之乱", "count": 1, "role": "endpoint"},
    ]
    wei = [
        {"cid": 98567237, "name": "刻魔的咏圣", "count": 1, "role": "starter"},
        {"cid": 96576187, "name": "光道恶魔 魏丝", "count": 2,
         "role": "normal_body_and_discard_cost"},
        {"cid": 28803166, "name": "红泪之魔 落泪", "count": 1,
         "role": "summon"},
        {"cid": 60764609, "name": "刻印群魔的刻魔锻冶师", "count": 1,
         "role": "gy_summon"},
        {"cid": 19000848, "name": "夜明之光 布幽", "count": 1,
         "role": "gy_search"},
        {"cid": 71593652, "name": "天国之乱", "count": 1, "role": "endpoint"},
    ]
    extra = [
        {"cid": 49867899, "name": "刻魔的大圣棺", "count": 1, "role": "extra"},
        {"cid": 2463794, "name": "刻魔的镇魂棺", "count": 1, "role": "extra"},
        {"cid": 28143384, "name": "大气吸收者", "count": 1, "role": "extra"},
    ]
    extra_unlock = extra + [
        {"cid": 46640168, "name": "刻魔 落泪之日", "count": 1,
         "role": "tian_fusion_target"}]
    for pid, main, ex, trade, ns, oc, st in [
        ("P_lurrie_minimal_1card", base, extra,
         ["起手1卡、不用通召",
          "失去墓地镇魂棺→失去红泪③对手回合与镇魂棺②装备",
          "天国之乱①仍缺额外融合目标"], False, 1, "verified_route_available"),
        ("P_wei_minimal_2card_typed", wei, extra,
         ["需额外1张恶魔族光属性手卡（丢弃代价）", "使用通常召唤",
          "保留墓地镇魂棺与红泪③对手回合线",
          "天国之乱①需再加1张融合目标"], True, 2, "verified_route_available"),
        ("P_wei_plus_fusion_unlock", wei, extra_unlock,
         ["多占1额外卡位", "引擎验证天国之乱①可发动", "仍保留原终场"],
         True, 2, "endpoint_engine_verified"),
    ]:
        sc, uns = _plan_counts(main, ex)
        plans.append({
            "plan_id": pid, "specified_main": main, "specified_extra": ex,
            "specified_count": sc, "unspecified_slots": uns,
            "tradeoffs": trade, "normal_summon_need": ns,
            "opening_card_need": oc, "status": st,
        })
    return plans


def run():
    opt = _load("optimize_r2510-2ff7ebb1cbe0.json")
    ep_o = _load("continue_r2510-2ff7ebb1cbe0.json")
    ep_l = _load("continue_lurrie.json")
    main_roles, extra_roles = _route_component_map()
    comps = []
    for cid, name, role in COMPONENTS:
        comps.append({
            "cid": cid, "name": name, "role": role,
            "route_roles": sorted(main_roles.get(cid, set()) |
                                  extra_roles.get(cid, set())),
            "copies": _copies_utility(cid, main_roles, extra_roles),
            "starter": cid in (98567237,),
            "extender": cid in (97651498, 96576187, 28803166, 60764609),
            "cost_card": cid in (96576187, 60764609, 97651498),
            "normal_summon": cid == 96576187,
        })
    return {
        "components": comps,
        "plans": component_plans(opt, ep_o, ep_l),
        "method": "route-level resources vs deck-level utility separated; "
                  "copies 2/3 are marginal unless enabling a distinct effect",
    }


def main(argv=None):
    P.utf8_stdio()
    P.ensure()
    res = run()
    P.write_json("package_compare.json", res)
    print("components=%d plans=%d" % (len(res["components"]),
                                      len(res["plans"])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
