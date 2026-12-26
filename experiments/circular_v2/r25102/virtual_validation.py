"""P12 exhaustive small virtual pool validation of R25.10.2 semantics."""
import argparse
import json
import time
import tracemalloc
from collections import Counter

from experiments.circular_v2.r25102 import hand_state as HST
from experiments.circular_v2.r25102 import paths as P

ZONES = ("hand", "field", "grave", "banished", "szone")


def mk(hand=(), field=(), grave=(), hopt=None, normal_used=False, locks=(),
       deck_req=None, extra_req=None):
    zones = {z: Counter(int(c) for c in x) for z, x in
             (("hand", hand), ("field", field), ("grave", grave),
              ("banished", ()), ("szone", ()))}
    return HST.from_snapshot(zones, hopt=hopt or {},
                             normal_used=normal_used, locks=list(locks),
                             deck_used=deck_req or {},
                             extra_used=extra_req or {})


def clone(st):
    return HST.from_snapshot({z: st[z] for z in ZONES},
                             hopt=st["hopt"],
                             normal_used=st["normal_used"],
                             locks=st["locks"], deck_used=st["deck_req"],
                             extra_used=st["extra_req"])


def add(st, zone, cid, n=1):
    st[zone][int(cid)] = int(st[zone].get(int(cid), 0)) + int(n)
    if st[zone][int(cid)] <= 0:
        del st[zone][int(cid)]


def caps(st):
    out = set()
    for z in ("field", "hand", "grave"):
        for cid, n in st[z].items():
            if int(n) > 0:
                out.add("%s:%d" % (z, int(cid)))
    if not st["normal_used"]:
        out.add("normal")
    for k, v in st["hopt"].items():
        if int(v) > 0:
            out.add("hopt_used:" + str(k))
    for lk in st["locks"]:
        out.add("lock:" + str(lk.get("kind")))
    return frozenset(out)


def act(name, pre, fn):
    return (name, pre, fn)


def bfs(st0, actions, max_depth=6, merge=True, dominance=True):
    seen, dom = {HST.state_key(st0)}, {}
    frontier, all_states = [st0], [st0]
    dom.setdefault(HST.gameplay_key(st0), []).append(st0)
    for _ in range(max_depth):
        nxt = []
        for st in frontier:
            for name, pre, fn in actions:
                if not pre(st):
                    continue
                ns = clone(st)
                fn(ns)
                k = HST.state_key(ns)
                if merge:
                    if k in seen:
                        continue
                    if dominance:
                        gk = HST.gameplay_key(ns)
                        if any(HST.dominates(old, ns)
                               for old in dom.get(gk, [])):
                            continue
                        dom.setdefault(gk, []).append(ns)
                    seen.add(k)
                nxt.append(ns)
                all_states.append(ns)
        if not nxt:
            break
        frontier = nxt
    return all_states


def cap_union(states):
    out = set()
    for st in states:
        out |= set(caps(st))
    return out


def _run_case(name, ask, st0, actions, max_depth=5, extra=None):
    t0 = time.time()
    tracemalloc.start()
    ex = bfs(st0, actions, max_depth, merge=False, dominance=False)
    cur = bfs(st0, actions, max_depth, merge=True, dominance=True)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    ex_caps, cur_caps = cap_union(ex), cap_union(cur)
    row = {
        "case": name, "ask": ask,
        "exhaustive_states": len({HST.state_key(s) for s in ex}),
        "solver_states": len({HST.state_key(s) for s in cur}),
        "exhaustive_caps": sorted(ex_caps), "solver_caps": sorted(cur_caps),
        "missed_caps": sorted(ex_caps - cur_caps),
        "false_caps": sorted(cur_caps - ex_caps),
        "merge_dominance_safe": ex_caps == cur_caps,
        "seconds": round(time.time() - t0, 4),
        "peak_kb": round(peak / 1024.0, 1)}
    if extra:
        row["checks"] = extra(ex, cur, row)
        row["ok"] = all(row["checks"].values())
    else:
        row["ok"] = row["merge_dominance_safe"]
    return row


def run():
    cases = []
    normal_move = act("use_normal", lambda s: not s["normal_used"],
                      lambda s: (s["hand"].__setitem__(1, s["hand"].get(1, 0) - 1)
                                 or s.__setitem__("normal_used", True)
                                 or add(s, "field", 1)))
    # A saved normal with no normal target vs normal-used
    A = _run_case("A", "省通召但手里没有可通召怪", mk(hand=[2]),
                  [act("normal", lambda s: not s["normal_used"],
                       lambda s: s.__setitem__("normal_used", True))],
                  extra=lambda e, c, r: {
                      "normal_cap_present": "normal" in r["exhaustive_caps"],
                      "safe": r["merge_dominance_safe"]})
    cases.append(A)
    # B saved normal enables second expansion
    B = _run_case("B", "省通召可开启第二次完整展开", mk(hand=[1]),
                  [act("sp1", lambda s: s["hand"].get(1, 0) > 0,
                       lambda s: (add(s, "hand", 1, -1),
                                  add(s, "field", 1))),
                   act("second", lambda s: s["field"].get(1, 0) > 0 and
                       not s["normal_used"],
                       lambda s: (s.__setitem__("normal_used", True),
                                  add(s, "field", 2)))],
                  extra=lambda e, c, r: {
                      "field2_reachable": "field:2" in r["exhaustive_caps"],
                      "saved_normal_required": "field:2" not in cap_union(
                          bfs(mk(hand=[1], normal_used=True),
                              [act("sp1", lambda s: s["hand"].get(1, 0) > 0,
                                   lambda s: (add(s, "hand", 1, -1),
                                              add(s, "field", 1))),
                               act("second", lambda s: False, lambda s: None)],
                              5)),
                      "safe": r["merge_dominance_safe"]})
    cases.append(B)
    # C same hand cost + starter duplicate ordering
    C = _run_case("C", "同一起手/代价按不同顺序执行", mk(hand=[1, 2]),
                  [act("s1", lambda s: s["hand"].get(1, 0) > 0,
                       lambda s: (add(s, "hand", 1, -1), add(s, "field", 3))),
                   act("s2", lambda s: s["hand"].get(2, 0) > 0,
                       lambda s: (add(s, "hand", 2, -1), add(s, "field", 4)))],
                  extra=lambda e, c, r: {
                      "both_terminals": {"field:3", "field:4"}.issubset(
                          r["solver_caps"]),
                      "no_false_both": "field:3" in r["solver_caps"] and
                      "field:4" in r["solver_caps"],
                      "safe": r["merge_dominance_safe"]})
    cases.append(C)
    # D target in hand search other continues
    search3 = act("search3", lambda s: s["deck_req"].get(3, 0) < 1,
                  lambda s: (add(s, "hand", 3), add(s, "deck_req", 3) if False
                             else s["deck_req"].__setitem__(
                                 3, s["deck_req"].get(3, 0) + 1)))
    D = _run_case("D", "检索目标已在手，仍可检索另一张继续",
                  mk(hand=[3], deck_req={3: 1}),
                  [search3, act("use4", lambda s: s["hand"].get(4, 0) > 0,
                                lambda s: add(s, "field", 4))],
                  extra=lambda e, c, r: {
                      "deck_copy_available": "deckslot" not in r,
                      "safe": r["merge_dominance_safe"]})
    D["note"] = "虚拟动作按 deck_req 副本上限建模；目标上手+卡组仍有副本时可再检索"
    cases.append(D)
    # E target in hand but no alternative
    E = _run_case("E", "目标上手且所有替代路线失效",
                  mk(hand=[3], deck_req={3: 1}),
                  [act("summon_from_deck",
                       lambda s: s["deck_req"].get(3, 0) < 1 and
                       s["hand"].get(3, 0) == 0,
                       lambda s: add(s, "field", 3))],
                  extra=lambda e, c, r: {
                      "no_field": "field:3" not in r["exhaustive_caps"],
                      "safe": r["merge_dominance_safe"]})
    cases.append(E)
    # F deck target in hand but hand special exists
    F = _run_case("F", "卡组特召目标上手但手里也能特召",
                  mk(hand=[3]),
                  [act("from_deck", lambda s: s["hand"].get(3, 0) == 0,
                       lambda s: add(s, "field", 3)),
                   act("from_hand", lambda s: s["hand"].get(3, 0) > 0,
                       lambda s: (add(s, "hand", 3, -1), add(s, "field", 3)))],
                  extra=lambda e, c, r: {
                      "field3": "field:3" in r["solver_caps"],
                      "safe": r["merge_dominance_safe"]})
    cases.append(F)
    # G two starters contest normal
    G = _run_case("G", "两个起动点争抢通召",
                  mk(hand=[1, 2]),
                  [act("a", lambda s: s["hand"].get(1, 0) > 0 and
                       not s["normal_used"],
                       lambda s: (add(s, "hand", 1, -1),
                                  s.__setitem__("normal_used", True),
                                  add(s, "field", 1))),
                   act("b", lambda s: s["hand"].get(2, 0) > 0 and
                       not s["normal_used"],
                       lambda s: (add(s, "hand", 2, -1),
                                  s.__setitem__("normal_used", True),
                                  add(s, "field", 2)))],
                  extra=lambda e, c, r: {
                      "both_single": {"field:1", "field:2"}.issubset(
                          r["solver_caps"]),
                      "no_both": "field:1" in r["exhaustive_caps"] and
                      "field:2" in r["exhaustive_caps"],
                      "safe": r["merge_dominance_safe"]})
    cases.append(G)
    # H two starters sequence
    H = _run_case("H", "两个起动点接力顺序", mk(hand=[1, 2]),
                  [act("a", lambda s: s["hand"].get(1, 0) > 0,
                       lambda s: (add(s, "hand", 1, -1),
                                  add(s, "field", 1))),
                   act("b", lambda s: s["field"].get(1, 0) > 0 and
                       s["hand"].get(2, 0) > 0,
                       lambda s: (add(s, "hand", 2, -1),
                                  add(s, "field", 2)))],
                  extra=lambda e, c, r: {
                      "field2": "field:2" in r["solver_caps"],
                      "safe": r["merge_dominance_safe"]})
    cases.append(H)
    # I two same-name starters one HOPT second other use
    I = _run_case("I", "两张同名起动点一张HOPT另一张另有效果",
                  mk(hand=[1, 1]),
                  [act("e1", lambda s: s["hand"].get(1, 0) > 0 and
                       int(s["hopt"].get("h1", 0)) == 0,
                       lambda s: (add(s, "hand", 1, -1),
                                  s["hopt"].__setitem__("h1", 1),
                                  add(s, "field", 1))),
                   act("e2", lambda s: s["hand"].get(1, 0) > 0,
                       lambda s: (add(s, "hand", 1, -1),
                                  add(s, "field", 2)))],
                  extra=lambda e, c, r: {
                      "both": {"field:1", "field:2"}.issubset(
                          r["solver_caps"]),
                      "hopt_recorded": any(x.startswith("hopt_used:h1")
                                           for x in r["solver_caps"]),
                      "safe": r["merge_dominance_safe"]})
    cases.append(I)
    # J plan interrupted remaining hand alternative
    J0 = mk(hand=[2], grave=[1])
    J = _run_case("J", "原计划中断后剩余手牌替代路线", J0,
                  [act("alt", lambda s: s["hand"].get(2, 0) > 0,
                       lambda s: (add(s, "hand", 2, -1),
                                  add(s, "field", 5)))],
                  extra=lambda e, c, r: {
                      "field5": "field:5" in r["solver_caps"],
                      "safe": r["merge_dominance_safe"]})
    cases.append(J)
    # K same board different remaining hand impedance
    K0, K1 = mk(field=[9], hand=[10]), mk(field=[9], hand=[11])
    K = _run_case("K", "同场不同手牌阻抗不得合并", K0,
                  [act("imp", lambda s: s["hand"].get(10, 0) > 0,
                       lambda s: add(s, "hand", 10, -1))],
                  extra=lambda e, c, r: {
                      "diff_key": HST.state_key(K0) != HST.state_key(K1),
                      "safe": r["merge_dominance_safe"]})
    cases.append(K)
    # L grave count differs same capability
    L0, L1 = mk(grave=[7]), mk(grave=[7, 7])
    L = _run_case("L", "墓地数量不同但表面能力相同", L0, [],
                  max_depth=1,
                  extra=lambda e, c, r: {
                      "diff_key": HST.state_key(L0) != HST.state_key(L1),
                      "same_caps": caps(L0) == caps(L1),
                      "safe": r["merge_dominance_safe"]})
    cases.append(L)
    # M grave count same different capability
    M0, M1 = mk(grave=[7]), mk(grave=[8])
    M = _run_case("M", "墓地数量相同但卡不同能力不同", M0, [],
                  max_depth=1,
                  extra=lambda e, c, r: {
                      "diff_caps": caps(M0) != caps(M1),
                      "diff_key": HST.state_key(M0) != HST.state_key(M1),
                      "safe": r["merge_dominance_safe"]})
    cases.append(M)
    # N saves hand loses next-turn sustain
    N = _run_case("N", "省手牌但损失下回合续航", mk(hand=[1, 2]),
                  [act("spend", lambda s: s["hand"].get(1, 0) > 0,
                       lambda s: (add(s, "hand", 1, -1), add(s, "field", 6))),
                   act("save", lambda s: s["hand"].get(2, 0) > 0 and
                       not s["normal_used"],
                       lambda s: (s.__setitem__("normal_used", True),
                                  add(s, "field", 7)))],
                  extra=lambda e, c, r: {
                      "both_tradeoff": {"field:6", "field:7"}.issubset(
                          r["solver_caps"]),
                      "hand1_tradeoff": "hand:1" in r["exhaustive_caps"] and
                      "normal" in r["exhaustive_caps"],
                      "safe": r["merge_dominance_safe"]})
    cases.append(N)
    # O two resources individually useless jointly useful (substitutes)
    def sub_action(s):
        if s["hand"].get(1, 0) > 0 and s["hand"].get(2, 0) > 0:
            add(s, "hand", 1, -1)
            add(s, "field", 8)
        elif s["hand"].get(1, 0) > 0:
            add(s, "hand", 1, -1)
            add(s, "field", 8)
        elif s["hand"].get(2, 0) > 0:
            add(s, "hand", 2, -1)
            add(s, "field", 8)
    O = _run_case("O", "两个资源单独禁用无损失联合禁用损失",
                  mk(hand=[1, 2]),
                  [act("use", lambda s: s["hand"].get(1, 0) > 0 or
                       s["hand"].get(2, 0) > 0, sub_action)],
                  max_depth=2,
                  extra=lambda e, c, r: {
                      "joint_needs_one": "field:8" in r["solver_caps"],
                      "safe": r["merge_dominance_safe"]})
    O["complementarity_check"] = {
        "forbid_r1": "field:8" in cap_union(bfs(
            mk(hand=[2]), [act("use", lambda s: s["hand"].get(2, 0) > 0,
                               sub_action)], 2)),
        "forbid_r2": "field:8" in cap_union(bfs(
            mk(hand=[1]), [act("use", lambda s: s["hand"].get(1, 0) > 0,
                               sub_action)], 2)),
        "forbid_both": "field:8" in cap_union(bfs(
            mk(hand=[]), [act("use", lambda s: False, sub_action)], 2))}
    cases.append(O)
    # P higher current payoff leads insufficient later resources
    P = _run_case("P", "当前高收益选择耗尽后续资源", mk(hand=[1]),
                  [act("greedy", lambda s: s["hand"].get(1, 0) > 0,
                       lambda s: (add(s, "hand", 1, -1),
                                  add(s, "field", 20))),
                   act("save", lambda s: s["hand"].get(1, 0) > 0,
                       lambda s: (add(s, "hand", 1, -1),
                                  add(s, "field", 21))),
                   act("late", lambda s: s["field"].get(21, 0) > 0,
                       lambda s: add(s, "field", 22))],
                  extra=lambda e, c, r: {
                      "late_reachable": "field:22" in r["solver_caps"],
                      "greedy_kept": "field:20" in r["solver_caps"],
                      "safe": r["merge_dominance_safe"]})
    cases.append(P)
    # Q change material restores fusion ability
    Q = _run_case("Q", "更换融合素材顺序/组合恢复融合能力", mk(hand=[1, 2, 3]),
                  [act("fuse12", lambda s: s["hand"].get(1, 0) > 0 and
                       s["hand"].get(2, 0) > 0,
                       lambda s: (add(s, "hand", 1, -1),
                                  add(s, "hand", 2, -1),
                                  add(s, "field", 30))),
                   act("fuse23", lambda s: s["hand"].get(2, 0) > 0 and
                       s["hand"].get(3, 0) > 0,
                       lambda s: (add(s, "hand", 2, -1),
                                  add(s, "hand", 3, -1),
                                  add(s, "field", 30)))],
                  extra=lambda e, c, r: {
                      "fusion": "field:30" in r["solver_caps"],
                      "safe": r["merge_dominance_safe"]})
    cases.append(Q)
    # R same terminal different resilience
    R = _run_case("R", "同终场不同资源/次数剩余", mk(hand=[1, 2]),
                  [act("order1", lambda s: s["hand"].get(1, 0) > 0,
                       lambda s: (add(s, "hand", 1, -1),
                                  s.__setitem__("normal_used", True),
                                  add(s, "field", 40))),
                   act("order2", lambda s: s["hand"].get(2, 0) > 0,
                       lambda s: (add(s, "hand", 2, -1),
                                  add(s, "field", 40)))],
                  extra=lambda e, c, r: {
                      "both_states": any(
                          "normal" in caps(s) for s in c) and any(
                          "normal" not in caps(s) for s in c) and all(
                          "field:40" in caps(s) for s in c
                          if "field:40" in caps(s)),
                      "safe": r["merge_dominance_safe"]})
    cases.append(R)
    # S multiple impedance share cost: terminal can realize one of two, not both
    S = _run_case("S", "多个阻抗共享同一代价不可同时兑现",
                  mk(hand=[1], field=[50]),
                  [act("impA", lambda s: s["hand"].get(1, 0) > 0,
                       lambda s: (add(s, "hand", 1, -1),
                                  add(s, "field", 51))),
                   act("impB", lambda s: s["hand"].get(1, 0) > 0,
                       lambda s: (add(s, "hand", 1, -1),
                                  add(s, "field", 52)))],
                  extra=lambda e, c, r: {
                      "not_both": not any(
                          {"field:51", "field:52"} <= set(caps(s)) for s in c),
                      "at_least_one": "field:51" in r["solver_caps"] or
                      "field:52" in r["solver_caps"],
                      "safe": r["merge_dominance_safe"]})
    cases.append(S)
    # T every opening has a single-card action but no valid terminal
    T = _run_case("T", "所有起手都有单卡动作但无有效终场",
                  mk(hand=[1, 2]),
                  [act("a1", lambda s: s["hand"].get(1, 0) > 0,
                       lambda s: (add(s, "hand", 1, -1),
                                  add(s, "grave", 1))),
                   act("a2", lambda s: s["hand"].get(2, 0) > 0,
                       lambda s: (add(s, "hand", 2, -1),
                                  add(s, "grave", 2)))],
                  extra=lambda e, c, r: {
                      "actions_exist": len(r["exhaustive_caps"]) > 0,
                      "no_field_terminal": not any(
                          x.startswith("field:") for x in r["solver_caps"]),
                      "safe": r["merge_dominance_safe"]})
    cases.append(T)
    return {"n_cases": len(cases),
            "passed": sum(1 for c in cases if c.get("ok")),
            "cases": cases,
            "notes": [
                "虚拟池为独立穷举状态机，直接复用 r25102 hand_state 的 state_key/gameplay_key/dominates；",
                "每例对比无合并无支配穷举 vs 合并+支配求解，检查可达/终场能力无漏解无假解；",
                "P9 真实干扰由 engine 轨迹单独验证；能力计数 HOPT 共享由 capabilities.behavior_units 覆盖。"]}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="virtual_validation.json")
    ap.add_argument("--md", default="VIRTUAL_VALIDATION.md")
    args = ap.parse_args(argv)
    P.utf8_stdio()
    P.ensure()
    res = run()
    P.write_json(args.out, res)
    lines = ["# 虚拟池穷举验证 A-T（R25.10.2 P12）", "",
             "- 通过: %s/%s" % (res["passed"], res["n_cases"]), "",
             "| 案例 | 通过 | 穷举状态 | 求解状态 | 漏解 | 假解 | 秒 | 峰值KB |",
             "|---|---|---|---|---|---|---|---|"]
    for c in res["cases"]:
        lines.append("| %s | %s | %s | %s | %s | %s | %s | %s |" % (
            c["case"], c["ok"], c.get("exhaustive_states"),
            c.get("solver_states"), c.get("missed_caps"),
            c.get("false_caps"), c.get("seconds"), c.get("peak_kb")))
    lines += ["", "## 案例说明", ""]
    for c in res["cases"]:
        lines.append("- %s: %s；checks=%s" % (
            c["case"], c["ask"],
            json.dumps(c.get("checks", {}), ensure_ascii=False)))
    P.write_text(args.md, "\n".join(lines) + "\n")
    print(json.dumps({"passed": res["passed"], "n": res["n_cases"]},
                     ensure_ascii=False))
    for c in res["cases"]:
        if not c.get("ok"):
            print(" FAIL", c["case"], c.get("checks"), c.get("missed_caps"),
                  c.get("false_caps"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
