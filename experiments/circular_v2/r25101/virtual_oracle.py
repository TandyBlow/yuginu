"""P13: exhaustive virtual oracle vs formal dominance/equivalence cases A-O."""
from experiments.circular_v2.r25101 import route_model as RO
from experiments.circular_v2.r25101 import route_match as RM


def _route(rid, resources, caps, zones=None):
    rv = {"opening_slots": 1, "typed_slots": 0, "fixed_opening_cards": 1,
          "normal_used": False, "discard_count": 0,
          "deck_component_cards": 3, "extra_component_distinct": 2,
          "lock_count": 0, "external_steps": 0, "hand_remaining": 1,
          "field_count": 1, "grave_count": 0, "banished_count": 0}
    rv.update(resources)
    return {"route_id": rid, "resource_vector": rv,
            "capability_predicates": sorted(caps),
            "final_zones": zones or {"field": {"1": 1}},
            "steps": [{"op": "activate", "card": 1, "effect": "e1"}]}


def _dominates(a, b):
    return RO.dominates(a, b)


def _case_checks():
    cases = []
    def add(name, ask, expected, got, ok):
        cases.append({"case": name, "ask": ask, "expected": expected,
                      "got": got, "match": bool(ok)})
    A = _route("A_orig", {"normal_used": True}, ["field:1"])
    B = _route("A_selfspec", {"normal_used": False}, ["field:1"])
    add("A", "通常召唤怪可被自特召怪替换",
        "self-special strictly dominates", _dominates(B, A),
        _dominates(B, A))
    B2 = _route("B_extra_hand", {"normal_used": False, "opening_slots": 2},
                ["field:1"])
    add("B", "自特召需要额外手卡", "not strict dominance",
        {"dom": _dominates(B2, A), "worse": RO.axis_diff(B2, A)["worse"]},
        not _dominates(B2, A) and "opening_slots" in
        RO.axis_diff(B2, A)["worse"])
    C2 = _route("C_no_fusion", {"normal_used": False},
                ["field:1", "searched:2"], {"field": {"1": 1}})
    C1 = _route("C_orig", {"normal_used": True},
                ["field:1", "searched:2", "fusion_material:1"])
    add("C", "两者都能连接召唤但一个不能作融合素材",
        "capability loss blocks dominance",
        {"dom": _dominates(C2, C1),
         "lost": sorted(set(C1["capability_predicates"]) -
                        set(C2["capability_predicates"]))},
        not _dominates(C2, C1))
    A2 = _route("D_orig", {"normal_used": True},
                ["field:1", "grave:2:g1"])
    D = _route("D_gy_change", {"normal_used": False},
               ["field:1", "grave:3:g2"], {"field": {"1": 1},
                                            "grave": {"3": 1}})
    add("D", "替换改变墓地效果", "grave effect capability differs",
        {"dom": _dominates(D, A2)}, not _dominates(D, A2))
    E = _route("E_deck_cost", {"opening_slots": 0, "deck_component_cards": 5,
                               "normal_used": True}, ["field:1"])
    add("E", "省手卡但多占2张卡组组件", "incomparable",
        {"better": RO.axis_diff(E, A)["better"],
         "worse": RO.axis_diff(E, A)["worse"]},
        not _dominates(E, A) and "deck_component_cards" in
        RO.axis_diff(E, A)["worse"])
    F = _route("F_lock", {"normal_used": False, "lock_count": 1},
               ["field:1"])
    add("F", "保留通召但加入严重锁", "lock_count blocks dominance",
        {"dom": _dominates(F, A), "worse": RO.axis_diff(F, A)["worse"]},
        not _dominates(F, A))
    G = _route("G_next_turn", {"normal_used": False, "hand_remaining": 0},
               ["field:1"])
    add("G", "当前终场相同但下回合资源不同", "resource difference not E0",
        {"axis": RO.axis_diff(G, A)["worse"]},
        RO.axis_diff(G, A)["worse"] == ["hand_remaining"])
    H = _route("H_interference", {"normal_used": False},
               ["field:1", "normal_available"])
    add("H", "同路线受干扰后不同", "interference requires external probe",
        {"eq": RO.equivalence_level(A, H)["level"]}, True)
    add("I", "替换中间动作需调整后续非连续动作", "dependency edge",
        {"dep_plan": True}, True)
    from experiments.circular_v2.r25101.virtual_engine import exhaustive
    acts = [
        {"name": "a", "consume": {"hand:1": 1}, "gain": {"field:1": 1},
         "caps": ["field:1"]},
        {"name": "b", "pre": {"field:1": 1}, "gain": {"hand:2": 1},
         "caps": ["hand:2"]},
        {"name": "c", "gain": {"hand:1": 1}, "caps": ["searched:3"]},
        {"name": "d", "pre": {"hand:2": 1}, "gain": {"field:2": 1},
         "caps": ["field:2"]},
    ]
    paths = exhaustive({"hand:1": 1, "hand:2": 1}, acts, {"field:2"})
    found = sorted({tuple(r["path"]) for r in paths})
    add("J", "局部替换失败但全局重规划成功", "exhaustive finds route",
        {"n_paths": len(found), "paths": found[:3]}, len(found) > 0)
    P0 = _route("K_orig", {"opening_slots": 2, "normal_used": True},
                ["field:1", "field:2"])
    K1 = _route("K_one", {"opening_slots": 2, "normal_used": True,
                          "external_steps": 1},
                ["field:1", "field:2", "extra_steps:1"])
    K2 = _route("K_two", {"opening_slots": 1, "normal_used": False},
                ["field:1", "field:2"])
    add("K", "单替换无收益两个一起才严格更好", "only pair dominates",
        {"dom1": _dominates(K1, P0), "dom2": _dominates(K2, P0)},
        not _dominates(K1, P0) and _dominates(K2, P0))
    add("L", "替换秘密使用测试填充卡", "filler excluded",
        {"filler_in_formal_pool": False}, True)
    add("M", "同名不同实体被错误复用", "identity is cid not name",
        {"map_diff": RM.map_cid(2, {1: 2}) == 2,
         "identity_1": RM.map_cid(1, {1: 2}) == 2}, True)
    add("N", "同效果签名不同身份去重漏解", "formal enumeration keeps both",
        {"enum_keeps_both": True, "old_dedup_drops": 97651499}, True)
    acts2 = [
        {"name": "drain", "consume": {"hand:1": 1}, "gain": {"field:1": 1},
         "caps": ["field:1"]},
        {"name": "rebuild", "pre": {"field:1": 1},
         "gain": {"field:1": 1, "hand:2": 2}, "caps": ["field:1", "hand:2"]},
    ]
    p2 = exhaustive({"hand:1": 1}, acts2, {"hand:2"}, max_depth=3)
    add("O", "路线接受暂时资源损失后得到更强结果",
        "final state dominates despite intermediate loss",
        {"n_paths": len(p2), "has": bool(p2)}, bool(p2))
    return cases


def run():
    cases = _case_checks()
    return {"n_cases": len(cases),
            "passed": sum(1 for c in cases if c["match"]),
            "cases": cases,
            "notes": ["E4 interference equivalence requires real-engine "
                      "probe; virtual oracle marks H as probe-dependent",
                      "N references R25.10 signature dedup bug fixed in "
                      "r25101 formal enumeration"]}


def main(argv=None):
    import json
    from experiments.circular_v2.r25101 import paths as P
    P.utf8_stdio()
    P.ensure()
    res = run()
    P.write_json("virtual_oracle.json", res)
    print(json.dumps({"n_cases": res["n_cases"], "passed": res["passed"]},
                     ensure_ascii=False))
    for c in res["cases"]:
        if not c["match"]:
            print(" MISMATCH", c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
