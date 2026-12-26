"""Generate combo, growth and necessity Markdown reports."""
from .report_utils import counts_text, load, nm, route_end, route_open, route_steps, write


def discovered_combos(exp, vr):
    c = exp.get("C_single_card") or {}
    d = exp.get("D_pseudo_one") or {}
    dt = exp.get("D_typed_variants") or {}
    e = exp.get("E_pairs") or {}
    f = exp.get("F_multi_card") or {}
    g = exp.get("G_extra") or {}
    h = exp.get("H_isolation") or {}
    lines = ["# 已发现组合与实验（P11 A-J）", "",
             "## 引擎验证路线（%d 条）" % len(vr), ""]
    for i, r in enumerate(vr, 1):
        lines += ["### %d. %s" % (i, r["route_id"]),
                  "- 类型=%s，收益层=%s，core=%s，深度=%s，起手：%s" % (
                      r["route_class"], r["yield"]["tier"],
                      r["core_relevance"], r["depth"], route_open(r)),
                  "- 终场：%s" % route_end(r),
                  "- 步骤：", route_steps(r), ""]
    lines += ["## C 单卡启动（仅咏圣）", "",
              "- 搜索路线数：%d；验证通过：%s" % (
                  c.get("n_routes", 0),
                  [(v["route_id"], v["ok"]) for v in c.get("verified") or []])]
    for r in (c.get("routes") or [])[:3]:
        lines.append("- %s 深度=%s 终场=%s 步骤=%s" % (
            r["route_id"], r["depth"],
            route_end(r), "；".join(x for x in r.get("narration") or [])))
    lines += ["", "## D 伪一卡启动与类型约束", "",
              "- 任意手卡（strict 未预绑定）：总路线 %s，伪一卡 %s；验证：%s" % (
                  d.get("n_total_routes"), d.get("n_pseudo_routes"),
                  [(v["route_id"], v["ok"]) for v in d.get("verified") or []])]
    for v in dt.get("variants") or []:
        lines.append("- 类型 %s（filter=%s）：路线 %s，类型分布 %s，验证 %s" % (
            v.get("variant"), v.get("filter"), v.get("n_routes"),
            v.get("route_classes"),
            [(x["route_id"], x["ok"]) for x in (v.get("verified") or [])[:3]]))
    lines += ["", "## E 二卡配合", ""]
    for p in e.get("pairs") or []:
        lines.append("- %s | 起手第二张=%s（示例 %s）| 检索卡=%s | 单卡层=%s/%s "
                     "联合层=%s | 换序测试=%s | 验证=%s" % (
                         p.get("route_id"), p.get("opening_second", {}).get(
                             "filter_desc"),
                         p.get("opening_second", {}).get("example_names"),
                         (p.get("searched_card") or {}).get("name"),
                         (p.get("single_target") or {}).get("tier"),
                         (p.get("single_second") or {}).get("tier"),
                         (p.get("joint") or {}).get("yield_tier"),
                         p.get("swapped_order"), p.get("verified")))
    lines += ["", "## F 三卡及以上组合", "",
              "- 找到 %d 条 opening>=3 路线；验证：%s" % (
                  f.get("n_multi_routes", 0),
                  [(v["route_id"], v["ok"]) for v in f.get("verified") or []])]
    for r in (f.get("routes") or [])[:3]:
        lines.append("- %s %s 起手=%s 终场=%s" % (
            r["route_id"], r["route_class"], route_open(r), route_end(r)))
    lines += ["", "## G 允许/禁止额外卡组", "",
              "- 禁止：路线 %s，最高层 %s；允许：路线 %s，最高层 %s，"
              "出现额外卡 %s 张，验证通过 %s/%s" % (
                  g.get("extra_disallowed", {}).get("n_routes"),
                  g.get("extra_disallowed", {}).get("max_tier"),
                  g.get("extra_allowed", {}).get("n_routes"),
                  g.get("extra_allowed", {}).get("max_tier"),
                  len(g.get("extra_allowed", {}).get("extra_cards") or []),
                  sum(1 for x in g.get("extra_allowed", {}).get("verified") or []
                      if x.get("ok")),
                  len(g.get("extra_allowed", {}).get("verified") or []))]
    lines += ["", "## H 同 setcode 隔离", "",
              "- 隔离：主卡禁 %s 张、额外禁 %s 张；隔离池路线 %s 条，停止=%s；"
              "验证=%s" % (
                  len(h.get("isolation", {}).get("blocked_main") or []),
                  len(h.get("isolation", {}).get("blocked_extra") or []),
                  h.get("n_routes"), h.get("stats", {}).get("stop_reason"),
                  [(v["route_id"], v["ok"]) for v in h.get("verified") or []])]
    for r in (h.get("routes") or [])[:3]:
        lines.append("- %s 起手=%s 终场=%s" % (
            r["route_id"], "deck=" + counts_text(r.get("deck_req") or {}),
            route_end(r)))
    return "\n".join(lines)


def growth(gr, an, exp, inter):
    plans = (an.get("plans") or {}).get("plans") or []
    lines = ["# 包体成长（P8）", "", "## 程序生成的轮次记录", "",
             "- 初始：%s" % gr.get("initial")]
    for rd in gr.get("rounds") or []:
        lines.append("- %s" % rd.get("narration"))
        lines.append("  - 新增路由：%s；新组件：%s；停止：%s" % (
            rd.get("verified_added"),
            [x["name"] for x in rd.get("components_new") or []],
            rd.get("stop_reason")))
    lines += ["", "停止判定：%s（converged=%s；预算耗尽不等于收敛，已显式标注）。" % (
        gr.get("stop_reason"), gr.get("converged")), "",
        "## 方向 A–J 与证据", ""]
    i = exp.get("I_upstream") or {}
    j = exp.get("J_interference") or {}
    h = exp.get("H_isolation") or {}
    g = exp.get("G_extra") or {}
    dirs = [
        ("A 新动点", "全池语义检索目标入口 %s 张，引擎验证 %s 张（锻冶师等）" % (
            i.get("n_starters"), i.get("n_engine_ok"))),
        ("B 补强动点", "已证路线共享组件与新增路线见每轮新增路由"),
        ("C 减少卡手", "超几何覆盖率驱动副本数：方案见下表"),
        ("D 回收死抽", "检索目标中墓地/丢弃可用 %s 张，丢弃触发 %s 张" % (
            (exp.get("B_search_scan") or {}).get("n_usable_gy"),
            (exp.get("B_search_scan") or {}).get("n_discard_trigger"))),
        ("E 提高上限", "允许额外卡组路线 %s 条，额外卡 %s 张" % (
            g.get("extra_allowed", {}).get("n_routes"),
            len(g.get("extra_allowed", {}).get("extra_cards") or []))),
        ("F 抗一次干扰", "10 种手牌陷阱注入 %s 次，存活 %s 次；灰流丽备用组件=光道恶魔 魏丝" % (
            (j.get("routes") or [{}])[0].get("summary", {}).get("injected"),
            (j.get("routes") or [{}])[0].get("summary", {}).get("survived"))),
        ("G 组件复用", "多条路线共享 咏圣/红泪/锻冶师/镇魂棺/大圣棺 等"),
        ("H 跨主题接入", "隔离后仍发现 %s 条路线；跨主题卡 大气吸收者/夜明之光/天国之乱/破械神王 等" % h.get("n_routes")),
        ("I 替代路线", "已证路线 %s 条；替代检索目标 光道魏丝/苏生栗子球/彩虹栗子球/锻冶师" % ((an.get("plans") or {}).get("n_verified_routes"))),
        ("J 反向利用代价/负面", "代价返回/解放/丢弃换新能力；灰流丽测试后备用入口继续到终场"),
    ]
    for name, ev in dirs:
        lines.append("- %s：%s" % (name, ev))
    lines += ["", "## 方案与覆盖（无固定 3/1）", ""]
    for p in plans:
        lines.append("- %s：主 %s + 类别 %s（%s）+ 填充 %s；主牌 %s；"
                     "首路线覆盖率 %.5f%s" % (
                         p["plan"], p["target_count"], p["category_count"],
                         p["category_desc"], p["filler_cards"],
                         p["main_specified"], p["opening_coverage_primary_route"],
                         "；三卡抗干扰覆盖率 %.5f" % p[
                             "resilience_opening_coverage_3card"]
                         if "resilience_opening_coverage_3card" in p else ""))
        lines.append("  - 主卡：%s" % counts_text(p.get("main_counts") or {}))
        lines.append("  - 额外：%s" % counts_text(p.get("extra_counts") or {}))
    return "\n".join(lines)


def necessity(nec, an):
    lines = ["# 组件必要性与可替代性（P9）", "",
             "反事实方法：移除该卡的全部主卡/手卡副本并补中性填充、额外卡组移除；"
             "对可替代槽位尝试引擎替换；移除后路线检查失败才记为需要。"
             "未逐一执行全池 ban 搜索与 disable-effect 的完整搜索，预算耗尽不等于不可替代。", ""]
    lines.append("分类计数：%s" % nec.get("summary"))
    for r in nec.get("routes") or []:
        lines += ["", "## 路线 %s（base_ok=%s）" % (r.get("route_id"),
                                                  r.get("base_ok"))]
        for x in r.get("components") or []:
            subs = x.get("substitute_tests") or []
            lines.append("- %s(%s) 角色=%s -> **%s**；移除测试 ok=%s（%s）；"
                         "替代测试=%s；其他路线使用=%s" % (
                             x["name"], x["cid"], x["roles"],
                             x["classification"], x["remove_test"]["ok"],
                             x["remove_test"].get("mismatch"),
                             [(s["name"], s["ok"]) for s in subs],
                             len(x.get("used_by_other_routes") or [])))
    lines += ["", "## 构筑副本数", ""]
    for p in (an.get("plans") or {}).get("plans") or []:
        lines.append("- %s：%s" % (p["plan"], counts_text(p.get("main_counts") or {})))
    lines += ["", "未出现在任何已证路线的卡不进入最终推荐；历史 R25.9 填充不沿用。"]
    return "\n".join(lines)
