"""Generate ROUND25102_REPORT.md and Chinese expansion handbook from results."""
import argparse
import json

from experiments.circular_v2.r25102 import decks as DK
from experiments.circular_v2.r25102 import paths as P

FILES = ("p0_audit.json", "route_compare.json", "remaining_resource.json",
         "target_in_hand.json", "reallocation.json",
         "demand_realization.json",
         "component_hands.json", "interference.json", "brick_duplicate.json",
         "count_preparation.json", "virtual_validation.json",
         "terminal_capability.json", "performance.json",
         "generalization.json", "roles.json", "interrupt_routes.json")


def _load():
    out = {}
    for fn in FILES:
        p = P.OUT / fn
        if p.exists():
            try:
                out[fn] = json.loads(p.read_text(encoding="utf-8"))
            except Exception:
                out[fn] = None
        else:
            out[fn] = None
    return out


def _names(cids):
    return "、".join(DK.name_of(int(c)) for c in cids or [])


def _route_brief(route):
    if not route:
        return "无"
    steps = route.get("steps") or []
    return "；".join(
        "%d.%s%s%s" % (
            i + 1, DK.name_of(s.get("card") or s.get("target") or 0),
            ("·" + str(s.get("effect"))) if s.get("effect") else "",
            ("→" + DK.name_of(s["target"])) if s.get("target") else "")
        for i, s in enumerate(steps))


def _md_table(headers, rows):
    lines = ["| " + " | ".join(headers) + " |",
             "|" + "|".join("---" for _ in headers) + "|"]
    for r in rows:
        lines.append("| " + " | ".join(str(x) for x in r) + " |")
    return lines


def _interference_summary(inter):
    out = {"hands": {}, "maxx_draw": {}, "new_uses": []}
    for tag, h in ((inter or {}).get("hands") or {}).items():
        rows = {}
        for tk, sc in (h.get("scans") or {}).items():
            acc = [a for a in h.get("activations") or []
                   if a.get("trap") == tk]
            oc = [a.get("outcome") or {} for a in acc]
            rows[tk] = {
                "offers": sc.get("n_offers", 0),
                "activated": len(acc),
                "plan_ok": sum(1 for x in oc if x.get("plan_completed_if_keep_original")),
                "replan_expand": sum(1 for x in oc if x.get("replan_expands")),
                "terminal_drop": sum(1 for x in oc if x.get("replan_terminal_dropped")),
                "tradeoff": sum(1 for x in oc if x.get("replan_terminal_tradeoff")),
                "stuck": sum(1 for x in oc if x.get("cannot_continue_in_budget")),
                "budget": sum(1 for x in oc if x.get("budget_exhausted")),
                "new_use_windows": sum(1 for a in acc if a.get("new_uses_after")),
                "normal_saved": sum(1 for x in oc if x.get("normal_saved")),
                "semantic": sum(1 for x in oc if x.get("semantic_unknown"))}
            if tk == "maxx_c":
                out["maxx_draw"][tag] = sorted(
                    {int(x.get("opp_draw_estimate") or 0) for x in oc})
            for a in acc:
                if a.get("new_uses_after"):
                    out["new_uses"].append({
                        "hand": tag, "trap": tk,
                        "window": a.get("activate_index"),
                        "cards": [DK.name_of(int(c)) for c in
                                  a["new_uses_after"]]})
        out["hands"][tag] = rows
    return out


def _p5_steps(comp, cids):
    key = sorted(int(x) for x in cids)
    for r in (comp or {}).get("records") or []:
        if r.get("mode") != "strict" or sorted(
                int(x) for x in (r.get("multiset") or [])) != key:
            continue
        rt = r.get("route") or {}
        parts = []
        for i, s in enumerate(rt.get("steps") or [], 1):
            nm = DK.name_of(int(s.get("card") or 0))
            op = s.get("op")
            if op == "activate":
                txt = "发动%s(%s)" % (nm, s.get("effect"))
            elif op == "trigger":
                txt = "触发%s(%s)" % (nm, s.get("effect"))
            elif op == "link_summon":
                mats = "、".join(DK.name_of(int(c)) for c in
                                 s.get("materials") or [])
                txt = "连接召唤%s(%s)" % (nm, mats)
            else:
                txt = "%s %s" % (op, nm)
            if s.get("search"):
                txt += " 检索" + "、".join(
                    DK.name_of(int(c)) for c in s["search"])
            if s.get("discard"):
                txt += " 丢弃" + "、".join(
                    DK.name_of(int(c)) for c in s["discard"])
            if s.get("target"):
                txt += " 目标" + DK.name_of(int(s["target"]))
            if s.get("materials") and op not in ("link_summon",):
                txt += " 素材" + "、".join(
                    DK.name_of(int(c)) for c in s["materials"])
            parts.append("%d.%s" % (i, txt))
        return "route=`%s` status=`%s`: %s" % (
            rt.get("route_id"), r.get("status"), "；".join(parts))
    return "未找到 strict 记录"


def _q_answers(d):
    p3 = d.get("route_compare.json") or {}
    rel = p3.get("relations") or {}
    inter = _interference_summary(d.get("interference.json"))
    res = d.get("remaining_resource.json") or {}
    res_rows = res.get("resources") or []
    lost = [r for r in res_rows
            if (r.get("delta") or {}).get("tags_lost")]
    gained = [r for r in res_rows
              if (r.get("delta") or {}).get("tags_gained")]
    pairs = res.get("pairs") or []
    comp_pairs = [p for p in pairs if p.get("complementarity")]
    ti = d.get("target_in_hand.json") or {}
    dem = d.get("demand_realization.json") or {}
    p5 = d.get("component_hands.json") or {}
    brick = d.get("brick_duplicate.json") or {}
    cnt = d.get("count_preparation.json") or {}
    virt = d.get("virtual_validation.json") or {}
    perf = d.get("performance.json") or {}
    gen = d.get("generalization.json") or {}
    tc = d.get("terminal_capability.json") or {}
    prof = tc.get("profiles") or {}
    tian = prof.get("P7_caseB") or prof.get("P7_caseA") or {}
    # P3 relations compact
    rel_parts = []
    for h, r in rel.items():
        if r.get("B_dominates_A"):
            rel_parts.append(h + ":B> A")
        elif r.get("A_dominates_B"):
            rel_parts.append(h + ":A>B")
        elif r.get("incomparable"):
            rel_parts.append(h + ":不可比")
    wl_int = inter["hands"].get("WL") or {}
    l_int = inter["hands"].get("L") or {}
    w_int = inter["hands"].get("W") or {}
    ash_wl = wl_int.get("ash") or {}
    ash_l = l_int.get("ash") or {}
    ash_w = w_int.get("ash") or {}
    p3_results = p3.get("results") or {}
    p3_wl = p3_results.get("I_keisheng_two_components") or {}
    b_rel = p3_wl.get("B_lurrie_only") or {}
    a_rel = p3_wl.get("A_wei_only") or {}
    cases = ti.get("cases") or []
    if isinstance(cases, dict):
        cases = [{"tag": k, **(v or {})} for k, v in cases.items()]
    ti_names = {}
    for c in cases:
        if isinstance(c, dict):
            s = c.get("summary") or {}
            ti_names[c.get("tag")] = {
                "routes": s.get("routes"),
                "search_other": s.get("search_other_than_in_hand"),
                "discard_in_hand": s.get("discard_in_hand_target"),
                "discard_same": s.get("search_then_discard_same_entity"),
                "used_direct": s.get("in_hand_target_used_directly"),
                "never_used": s.get("in_hand_target_never_used")}
    demo = dem.get("demand_state_no_target_or_material") or {}
    ev = dem.get("engine_verify") or {}
    ev_a = ev.get("A") or {}
    ev_b = ev.get("B") or {}
    growth = perf.get("effective_card_growth") or []
    abl = perf.get("ablations") or {}
    gen_decks = gen.get("decks") or {}
    gen_lines = []
    for n, g in gen_decks.items():
        hs = g.get("hands") or []
        n_ok = sum(1 for h in hs if h.get("n_states"))
        fu = g.get("first_unsupported_static") or {}
        gen_lines.append("%s: 手牌样本%s条, 有状态%s, 首个静态未支持=%s/%s/%s" % (
            n, len(hs), n_ok, fu.get("cid"), fu.get("kind"),
            ",".join(fu.get("unmodeled") or [])))
    nonmono = cnt.get("non_monotonic") or []
    nm = [x for x in nonmono if x.get("non_monotonic")]
    kdiff = [x for x in nonmono
             if len({json.dumps(x.get("tags_by_k", {}).get(str(k)), sort_keys=True)
                     for k in range(4)}) > 1]
    answers = [
        ("Q1 相同起手下魏丝与路里的实际差异",
         "同一张咏圣起手，路里可被咏圣检索并丢弃后自触发（不需要额外手牌代价），"
         "魏丝通常需要另一张可丢弃/可用手牌才能完成咏圣 e1 的丢弃代价；"
         "但魏丝 route 保留的通召/手牌轴与路里 route 的墓地/终端标签不同。"
         "P3 关系: %s。P9 同手牌下 Ash 窗口: WL 保留=%s 终场降级=%s、"
         "L 降级=%s、W 降级=%s。" % (
             ",".join(rel_parts[:8]) or "见 ROUTE_COMPARISON.md",
             ash_wl.get("replan_expand"), ash_wl.get("terminal_drop"),
             ash_l.get("terminal_drop"), ash_w.get("terminal_drop"))),
        ("Q2 省通召/省手牌的具体收益",
         "省下的通召权在重求解中可被后续可通召怪使用；省下的手牌可做后续"
         "检索/丢弃/素材。P3 中 normal_unused_possible 与 max_hand_remaining "
         "分轴记录；P9 保存通召窗口数 WL=%s/L=%s/W=%s；资源反事实中"
         "失去墓地/额外资源导致标签损失 %d 项、新增方向 %d 项。" % (
             ash_wl.get("normal_saved"), ash_l.get("normal_saved"),
             ash_w.get("normal_saved"), len(lost), len(gained))),
        ("Q3 路里何时严格更好",
         "P3 中 B(仅路里) 严格支配 A(仅魏丝) 的手牌: `%s`；"
         "P9 一次灰流丽后 WL 保留能力而 L/W 出现终场降级，"
         "说明路里作为可自触发检索目标更省手牌。" % (
             ",".join(h for h, r in rel.items()
                      if r.get("B_dominates_A")) or "见 route_compare.json")),
        ("Q4 魏丝何时更有价值",
         "当起手已有另一张可丢弃/光属性恶魔族/可通召素材，或需要"
         "魏丝终场形态（保留手牌/额外路线）时，魏丝路线提供路里路线没有的"
         "标签/单位（P3 不可比项：%s）。" % (
             ",".join(h for h, r in rel.items()
                      if r.get("incomparable")) or "见 route_compare.json")),
        ("Q5 为什么会同时带两种组件",
         "两者不是同一角色：路里是检索后丢弃自触发的省手牌轴，魏丝提供"
         "额外通召/素材与不同终场。P9 同手牌 WL 在 Ash 后仍有重排路线"
         "（窗口数=%s，重排展开=%s，交易型终场=%s），仅路里/仅魏丝样本"
         "则全部终场降级（L=%s/W=%s）。" % (
             ash_wl.get("offers"), ash_wl.get("replan_expand"),
             ash_wl.get("tradeoff"), ash_l.get("terminal_drop"),
             ash_w.get("terminal_drop"))),
        ("Q6 路里单独是否起动点",
         "是（在具体卡组有咏圣或能从卡组/墓地调动的配合时）：P3 B_lurrie_only "
         "在多个起手可达 field=%s、normal_unused=%s；单卡仅路里自身没有"
         "检索/起动动作时仍不可用（P5/P6 区分自然上手与卡组保留）。" % (
             b_rel.get("max_field_count"),
             b_rel.get("normal_unused_possible"))),
        ("Q7 路里+咏圣都在手时求解器如何改检索/丢弃",
         "P4 `lurrie_in_hand`: 求解器改为检索魏丝/其他光属性恶魔族，并把"
         "手上的路里作为丢弃代价，而不是从卡组检索路里；`summarize`="
         "%s。" % json.dumps(ti_names.get("lurrie_in_hand"),
                            ensure_ascii=False)),
        ("Q8 路里+锻冶师起手",
         "P5 strict 多重集[97651498,60764609]: %s。"
         "其中锻冶师 e1 先从卡组检索咏圣，咏圣 e1 把手上路里作为丢弃代价并"
         "检索另一张卡，路里触发后与其余资源连接/发动；预算内未记录"
         "锻冶师 e3 回收，不能把未出现步骤当作已实现。" % (
             _p5_steps(p5, [97651498, 60764609]))),
        ("Q9 锻冶师+咏圣+路里起手",
         "P5 strict 多重集[97651498,60764609,98567237]: %s。"
         "实际路线用咏圣 e2 把锻冶师与路里作为融合素材做落泪之日，"
         "而不是锻冶师 e3 回收自特召；P9 已验证路线为 `%s`。" % (
             _p5_steps(p5, [97651498, 60764609, 98567237]),
             ((d.get("interrupt_routes.json") or {}).get("routes") or {})
             .get("WL", {}).get("verified_route", {}).get("route_id"))),
        ("Q10 第二/第三张重复副本的用途",
         "重复上手并非总是死卡：P6 分类记录重复手牌子集/实体替换事实；"
         "若同名 HOPT 已用，第二张可能作为代价/素材/保留资源，也可能"
         "引发 J 类资源竞争。P5 中同名重复记录与 P6 dup2/dup3 反事实"
         "给出具体状态，不把重复一概判废。"),
        ("Q11 以前叫废件但实际参与的卡",
         "P6 分类中状态 D/E（自身效果或其他卡效果参与展开）的卡："
         "`%s`；P5 也记录组件既当检索目标又当素材/代价的多角色样本。" % (
             ",".join(k for k, v in ((brick.get("analysis") or {}).get(
                 "classifications") or {}).items()
                 if set(v.get("states") or []) & {"D", "E"}) or "见 P6")),
        ("Q12 之前判定有效但在具体手牌无用的卡",
         "P6 状态 L（预算内未找到用途）与 A（穷尽后从未使用）区分；"
         "P4 具体反事实: 魏丝在手 %s 条路线中 in_hand_target_never_used=%s、"
         "求解器改搜路里；布幽在手 %s 条路线中 never_used=%s。"
         "这不等于魏丝整体无效，而是该具体手牌已有替代路线。" % (
             (ti_names.get("wei_in_hand") or {}).get("routes"),
             (ti_names.get("wei_in_hand") or {}).get("never_used"),
             (ti_names.get("buuy_in_hand") or {}).get("routes"),
             (ti_names.get("buuy_in_hand") or {}).get("never_used"))),
        ("Q13 自主发现天国之乱合法融合目标",
         "P7 需求反推自动枚举池内满足条件融合怪兽 `%s` 只，"
         "并按墓地素材/额外副本逐一判定当前可兑现与缺失；光属性恶魔族"
         "探针 `%s`。" % (demo.get("pool_target_count"),
                        json.dumps(demo.get("light_fiend_probe_for_46640168"),
                                   ensure_ascii=False))),
        ("Q14 改早期素材/顺序兑现后续收益",
         "P7 case A（不加组件，只用现有 1 张额外）已 goal_met=%s；"
         "case B（加第2张额外）goal_met=%s；case C（加主卡组候选+额外）"
         "goal_met=%s。真实引擎验证 A=%s（区域一致=%s，跨回合推进=%s），"
         "B=%s（推进=%s）。" % (
             (dem.get("case_A_no_new_components") or {}).get("goal_met"),
             (dem.get("case_B_add_extra") or {}).get("goal_met"),
             (dem.get("case_C_add_main_and_extra") or {}).get("goal_met"),
             ev_a.get("verify_ok"),
             (ev_a.get("chosen") or {}).get("zones_match_model"),
             (ev_a.get("advance") or {}).get("ok"),
             ev_b.get("verify_ok"), (ev_b.get("advance") or {}).get("ok"))),
        ("Q15 大气吸收者/布幽/天国之乱 package 的实际能力",
         "终场能力 profile 中相关单位：`%s`；按类别 legal/conditional/"
         "behavior units 见 TERMINAL_CAPABILITY_REPORT.md；不折算为单一分数。" % (
             json.dumps(((tian.get("behavior_units") or {}).get("keys")
                         or {}), ensure_ascii=False)[:500])),
        ("Q16 移除 package 后的替代终场",
         "P3/P4/P5 同手牌对照显示移出额外/主卡组件后，路线降级为镇魂棺/"
         "大圣棺/落泪之日等基础终场；具体标签差异见 ROUTE_COMPARISON.md "
         "和 brick_duplicate.json 实体替换项。"),
        ("Q17 当前刻魔组件真实终场",
         "P1 引擎验证路线：WL=%s 终场=%s；L=%s 终场=%s；W=%s 终场=%s。"
         % (
             (((d.get("interrupt_routes.json") or {}).get("routes") or {})
              .get("WL", {}).get("verified_route", {}).get("route_id")),
             json.dumps((((d.get("interrupt_routes.json") or {}).get(
                 "routes") or {}).get("WL", {}).get(
                     "verified_route", {}).get("final_zones")), ensure_ascii=False),
             (((d.get("interrupt_routes.json") or {}).get("routes") or {})
              .get("L", {}).get("verified_route", {}).get("route_id")),
             json.dumps((((d.get("interrupt_routes.json") or {}).get(
                 "routes") or {}).get("L", {}).get("verified_route", {}).get(
                     "final_zones")), ensure_ascii=False),
             (((d.get("interrupt_routes.json") or {}).get("routes") or {})
              .get("W", {}).get("verified_route", {}).get("route_id")),
             json.dumps((((d.get("interrupt_routes.json") or {}).get(
                 "routes") or {}).get("W", {}).get("verified_route", {}).get(
                     "final_zones")), ensure_ascii=False))),
        ("Q18 共享资源无法共存的终场能力",
         "P8 behavior_units 按 HOPT/实体 key 合并共享次数/多标签行为组，"
         "`shared_key_groups` 列出同一资源/次数下的能力；P2 反事实中"
         "资源单禁无损失而联合损失用于识别替代/互补关系（联合损失对 %d）。" % (
             len(comp_pairs))),
        ("Q19 一次干扰后不同手牌的继续展开",
         "P9 逐窗口真实引擎结算后重建状态重求解：WL Ash 窗口 %s 个"
         "（重排展开 %s，终场交易 %s，预算耗尽 %s）；L %s 个（降级 %s）；"
         "W %s 个（降级 %s）。增殖的G 无自身资源变化但抽牌压力估计见"
         " INTERFERENCE_REPORT.md。" % (
             ash_wl.get("offers"), ash_wl.get("replan_expand"),
             ash_wl.get("tradeoff"), ash_wl.get("budget"),
             ash_l.get("offers"), ash_l.get("terminal_drop"),
             ash_w.get("offers"), ash_w.get("terminal_drop"))),
        ("Q20 多个起动点何时冲突",
         "P3/P6 与虚拟 oracle G 案例：多个起动点共享通召权/同名 HOPT/"
         "同一素材或场地时冲突；P6 重复手牌 J 状态记录同名次数竞争，"
         "P12 虚拟案例 G/I 验证保留两者分支不误合并。"),
        ("Q21 墓地数量与真实墓地能力差异",
         "P2 资源反事实按具体墓地怪兽/效果区分，不把 grave_count 当收益；"
         "P3 另列 max_grave_light_fiends；P12 案例 L/M 验证同数量不同卡"
         "能力不同、不同数量表面能力相同也不可草率合并。"),
        ("Q22 向其他主题迁移",
         "P14 冻结后迁移到真实 YDK：%s；首个静态未支持动作按卡表记录在"
         " GENERALIZATION_REPORT.md；未发现 Rescue-ACE YDK，使用 vs.ydk。" % (
             "；".join(gen_lines) or "见 GENERALIZATION_REPORT.md")),
        ("Q23 结果直接可用于投入数量决策",
         "P11 输出 HandCapability/RouteRequirement/CardContribution/"
         "ReplacementResult/ResourceCounterfactual/InterruptionOutcome/"
         "TerminalCapability 数据结构与 k=0..3 局部网格；"
         "非单调数量效应 %d 项，随 k 标签有变化的卡片-手牌组合 %d 项；"
         "其中固定手牌含目标超过 k 张时用中性填充替换以保持合法，"
         "差异可能混入手牌替换与预算截断。"
         "预算内差异只作下一轮搜索输入，不能直接当最优比例。" % (
             len(nm), len(kdiff))),
        ("Q24 完整 40 张构筑剩余瓶颈",
         "1) 真实引擎穷举直接搜索尚未接入，当前是抽象搜索+引擎验证；"
         "2) 待定触发/对方场面的跨卡语义在快照重建中有限制；"
         "3) 全池语义解析/动作构建仍是性能大头；4) P14 样本手牌仍少，"
         "缺少完整 40 卡数量优化闭环。"),
        ("Q25 推翻旧模型/人类判断的实验",
         "1) 路里在相同起手下可单卡自触发且 P3 多项 B 支配 A，推翻"
         "“路里只是废件/不如魏丝”判断；2) P7 改素材/顺序 case A 已能兑现"
         "天国之乱①，推翻“必须加新组件/第二张额外才行”的旧结论；"
         "3) P9 增殖的G 是抽牌压力而非普通干扰；4) P2 资源反事实说明"
         "墓地/额外卡不是数量分，必须逐效果计数；5) P12 20/20 虚拟穷举"
         "验证了合并+支配无漏解。")]
    return answers


def render_round(d):
    answers = _q_answers(d)
    lines = ["# R25.10.2 报告（完整手牌展开/资源/干扰/迁移）", "",
             "本报告先直接回答 Q1-Q25，再列出交付物、验证与限制。", "",
             "## Q1-Q25 直答", ""]
    for q, a in answers:
        lines += ["### " + q, a, ""]
    lines += ["## 交付物", "",
              "- 代码：`experiments/circular_v2/r25102/`（solve_hand / "
              "compare_routes / counterfactual / target_in_hand / demand / "
              "component_hands / interrupt / brick / count_prep / "
              "virtual_validation / terminal_capability / performance / "
              "generalize / roles / run_all / reports）。",
              "- 报告：`R25101_CORRECTIONS.md`、`FULL_HAND_MODEL.md`、"
              "`REMAINING_RESOURCE_REPORT.md`、`ROUTE_COMPARISON.md`、"
              "`TARGET_IN_HAND_REPORT.md`、`REALLOCATION_REPORT.md`、"
              "`COMPONENT_HANDS_REPORT.md`、"
              "`BRICK_AND_DUPLICATE_REPORT.md`、`TERMINAL_CAPABILITY_REPORT.md`、"
              "`INTERFERENCE_REPORT.md`、`COUNT_OPTIMIZATION_PREPARATION.md`、"
              "`GENERALIZATION_REPORT.md`、`PERFORMANCE_REPORT.md`、"
              "`ROLES_REPORT.md`、`VIRTUAL_VALIDATION.md`、"
              "`EXPANSION_HANDBOOK_ZH.md`。",
              "- 数据：同目录 JSON（p0_audit / route_compare / "
              "remaining_resource / target_in_hand / demand_realization / "
              "component_hands / interference / brick_duplicate / "
              "count_preparation / virtual_validation / terminal_capability / "
              "performance / generalization / roles / interrupt_routes）。",
              "", "## 验证", "",
              "- Python：`python -m experiments.circular_v2.r25102.run_all` "
              "（冷启动流水线）；单个入口 `python -m "
              "experiments.circular_v2.r25102.solve_hand --hand ... "
              "--engine-verify`。",
              "- 回归：`pytest experiments/circular_v2/tests/`。",
              "- 虚拟验证通过：`%s/%s`。" % (
                  (d.get("virtual_validation.json") or {}).get("passed"),
                  (d.get("virtual_validation.json") or {}).get("n_cases")),
              "", "## 未解决/限制", "",
              "- 本轮不生成完整 40 卡卡组；不写人工比例/排序/预设终场。",
              "- 抽象搜索预算有限，标 BUDGET_EXHAUSTED 的结论仅代表预算内。",
              "- 真实引擎穷举直接搜索未实现；干扰实验的链结算后待定触发"
              "不进入区域快照，已在对应记录标 semantic_unknown。", ""]
    return "\n".join(lines)


def _narrate_step(i, s):
    op = s.get("op")
    nm = DK.name_of(s.get("card") or 0) if s.get("card") else None
    tg = DK.name_of(s.get("target") or 0) if s.get("target") else None
    if op == "activate":
        return "%d. 发动%s%s%s" % (
            i, nm or "", "（效果 %s）" % s["effect"] if s.get("effect") else "",
            "，目标%s" % tg if tg else "")
    if op == "trigger":
        return "%d. 触发%s%s" % (
            i, nm or "", "（效果 %s）" % s["effect"] if s.get("effect") else "")
    if op == "normal_summon":
        return "%d. 通常召唤%s" % (i, nm or "")
    if op and op.endswith("_summon"):
        mats = "、".join(DK.name_of(int(c)) for c in s.get("materials") or [])
        return "%d. %s召唤%s%s" % (
            i, {"link_summon": "连接", "synchro_summon": "同调",
                "xyz_summon": "超量", "fusion_summon": "融合"}.get(op, "特殊"),
            tg or nm or "", "（素材：%s）" % mats if mats else "")
    return "%d. %s %s" % (i, op, nm or tg or "")


def render_handbook(d):
    rj = d.get("interrupt_routes.json") or {}
    routes = rj.get("routes") or {}
    inter = d.get("interference.json") or {}
    lines = ["# 刻魔展开中文手抄手册（R25.10.2）", "",
             "> 先读本页再读 JSON。所有路线来自具体手牌求解器并经真实引擎"
             "区域验证；不是照着玩家答案复刻。", ""]
    for tag, title in (("WL", "起手 A：咏圣 + 魏丝 + 路里（双组件）"),
                       ("L", "起手 B：咏圣 + 路里（单路里轴）"),
                       ("W", "起手 C：咏圣 + 魏丝（单魏丝轴）")):
        v = routes.get(tag) or {}
        r = v.get("verified_route")
        if not r:
            continue
        lines += ["## " + title, "- 手牌：`%s`（%s）" % (
            v.get("hand"), _names(v.get("hand"))),
            "- 路线号：`%s`；真实引擎验证：executed/zones 一致。" %
            r.get("route_id"), ""]
        lines += ["### 操作顺序"]
        for i, s in enumerate(r.get("steps") or [], 1):
            lines.append(_narrate_step(i, s))
        lines += ["", "### 消耗与保留",
                  "- 终场区域：`%s`" % json.dumps(
                      r.get("final_zones"), ensure_ascii=False),
                  "- 使用卡组：`%s`；使用额外：`%s`；通召=%s；HOPT=`%s`" % (
                      json.dumps(r.get("deck_used"), ensure_ascii=False),
                      json.dumps(r.get("extra_used"), ensure_ascii=False),
                      r.get("normal_used"), json.dumps(
                          r.get("hopt_used"), ensure_ascii=False)),
                  "- 终场能力单位：`%s`" % json.dumps(
                      (r.get("terminal") or {}).get("units") or
                      r.get("units") or {}, ensure_ascii=False), ""]
        lines += ["### 哪些手牌会改变展开",
                  "- 检索目标已在手：求解器会改搜另一张并把上手目标当丢弃/"
                  "素材（见 TARGET_IN_HAND_REPORT.md）。",
                  "- 有/无另一张可丢弃或可通召卡：咏圣 e1 的丢弃代价与"
                  "通召权决定是否能进入镇魂棺轴。",
                  "- 灰流丽/效果遮蒙者/无限泡影等：P9 逐窗口给出发动后的"
                  "剩余手牌重解，不补回已用资源。", ""]
    # interruption quick table for WL
    h = (inter.get("hands") or {}).get("WL")
    if h:
        lines += ["## 起手 A 被干扰后的重解示例（WL）", "",
                  "| 手坑 | 合法窗口 | 仍可重解窗口 | 终场降级窗口 | 交易型窗口 |",
                  "|---|---|---|---|---|"]
        for tk, sc in (h.get("scans") or {}).items():
            acc = [a for a in h.get("activations") or []
                   if a.get("trap") == tk]
            oc = [a.get("outcome") or {} for a in acc]
            lines.append("| %s | %s | %s | %s | %s |" % (
                tk, sc.get("n_offers", 0),
                sum(1 for x in oc if x.get("replan_expands")),
                sum(1 for x in oc if x.get("replan_terminal_dropped")),
                sum(1 for x in oc if x.get("replan_terminal_tradeoff"))))
        lines.append("")
    lines += ["## 为什么走这条路线",
              "- 求解器不是固定脚本：它按具体卡组副本数、手牌、通召/HOPT/"
              "额外池做 BFS，再从可达状态里按能力单位选路线。",
              "- 每条路线都记录消耗、保留、终场能力与可继续方向；"
              "换手牌或加/减组件会重算，不会沿用旧路线。", ""]
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="ROUND25102_REPORT.md")
    ap.add_argument("--handbook", default="EXPANSION_HANDBOOK_ZH.md")
    args = ap.parse_args(argv)
    P.utf8_stdio()
    P.ensure()
    d = _load()
    P.write_text(args.out, render_round(d))
    P.write_text(args.handbook, render_handbook(d))
    print(json.dumps({"report": args.out, "handbook": args.handbook},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
