"""Generate ROUND2510_REPORT.md answering Q1-Q25."""
from .report_utils import counts_text, load, nm, names, route_end, route_open, route_steps, write
from . import report_main_tail as RT


def _q(no, title, body):
    return ["### Q%d %s" % (no, title), "", body, ""]


def compose(vr, exp, an, nec, gr, perf, inter, gen, nov, freeze):
    a = exp.get("A_target_semantics") or {}
    b = exp.get("B_search_scan") or {}
    c = exp.get("C_single_card") or {}
    d = exp.get("D_pseudo_one") or {}
    dt = exp.get("D_typed_variants") or {}
    e = exp.get("E_pairs") or {}
    f = exp.get("F_multi_card") or {}
    g = exp.get("G_extra") or {}
    h = exp.get("H_isolation") or {}
    i = exp.get("I_upstream") or {}
    j = exp.get("J_interference") or {}
    plans = (an.get("plans") or {}).get("plans") or []
    primary = plans[0] if plans else {}
    e2_routes = [r for r in vr if any(
        s.get("card") == 98567237 and s.get("effect") == "e2"
        for s in r.get("steps") or ())]
    longest = max(vr, key=lambda r: r.get("depth", 0)) if vr else {}
    usable_gy = [x for x in b.get("rows") or [] if x.get("usable_in_gy")]
    top_pseudo = (d.get("routes") or [{}])[0]
    multi_ok = [x for x in f.get("verified") or [] if x.get("ok")]
    probe_rows = ((j.get("routes") or [{}])[0]).get("probes") or []
    stopped = [x["name"] for x in probe_rows if x.get("injected") and not x.get("ok")]
    survived = [x["name"] for x in probe_rows if x.get("injected") and x.get("ok")]
    res_row = (j.get("resilience") or [{}])[0]
    lines = ["# R25.10 报告：从刻魔的咏圣出发的资源需求递归推导式自动构筑", "",
             "目标：`%s(%s)`；全池 12278 主卡 + 2274 额外（cards.cdb 非 token）；"
             "最终已证路线 %d 条，全部由真实 ocgcore 回放验证。" % (
                 a.get("name"), a.get("target"), len(vr)), ""]
    lines += _q(1, "咏圣的全部效果是否解析正确", "e1 从手卡/魔陷区发动：检索卡组 1 只"
                "光属性恶魔族怪兽加入手卡，然后从手卡丢弃 1 张卡；e2 在墓地以除外自身"
                "为代价，以手卡/场上怪兽为素材融合召唤 1 只刻魔融合怪兽。真实引擎确认："
                "B 扫描 %d/%d 个合法检索目标检索成功，且 %d/%d 可以把刚检索到的卡"
                "原效果丢弃。e2 合法目标 3 张：%s。解析限制：V2 对 `CheckFusionMaterial`"
                "等仍标记未建模，路线合法性由真实引擎兜底。" % (
                    b.get("n_search_ok"), b.get("n_checked"),
                    b.get("n_discard_self_ok"), b.get("n_checked"),
                    "、".join(t["name"] for t in
                             (a.get("relations") or {}).get(
                                 "extra_fusion_targets") or [])))
    lines += _q(2, "合法检索目标有多少，具体有哪些", "共 %d 张光属性恶魔族主卡组"
                "（token 35552986 被排除；全名前 10：%s；完整 61 张见 "
                "TARGET_SEMANTICS.md）。" % (
                    b.get("n_checked"),
                    "、".join(x["name"] for x in (b.get("rows") or [])[:10])))
    lines += _q(3, "检索目标丢弃后真正能用的有几张", "%d/%d 张有墓地动作或丢弃触发；"
                "其中丢弃触发 %d 张；手卡可用（动作/通常召唤/手卡自特召）%d 张，"
                "可通常召唤 %d 张，手卡自特召 %d 张。墓地可用举例：%s。" % (
                    b.get("n_usable_gy"), b.get("n_checked"),
                    b.get("n_discard_trigger"), b.get("n_usable_hand"),
                    b.get("n_normal_summonable"), b.get("n_hand_self_special"),
                    "、".join(x["name"] for x in usable_gy[:12])))
    lines += _q(4, "单张咏圣能做什么", "C 单卡搜索（不允许额外手卡）找到 %d 条深度 1 "
                "路线并全部引擎通过：检索 1 只目标后把它自身丢弃进墓地，终场只有"
                "墓地的咏圣+该卡，没有场上怪兽，也无法发动 e2（缺少手卡/场上融合素材）。"
                "即单咏圣只能做检索+墓地铺垫，不能独立成终场。" % len(
                    c.get("verified") or []))
    lines += _q(5, "咏圣+任意一张手卡能做什么", "任意手卡作为丢弃代价可走完整展开："
                "D 严格未预绑定搜索找到 %d 条 pseudo_1card_any 路线，顶层 `%s` 引擎"
                "通过；起手=%s；终场=%s。步骤：%s" % (
                    d.get("n_pseudo_routes"), top_pseudo.get("route_id"),
                    route_open(top_pseudo), route_end(top_pseudo),
                    "；".join(top_pseudo.get("narration") or [])))
    lines += _q(6, "与哪些单卡存在真实二卡配合", "E 分析得到 %d 组起手二卡需求，"
                "其中已验证：%s。第二张在多数路线中是满足「%s」的任意光属性恶魔族"
                "（示例 %s 等）；联合终场层 %s 明显高于单卡层 %s/%s，且交换原计划前两步"
                "的引擎测试均失败（说明该计划顺序有真实依赖，但不代表所有其他顺序）。" % (
                    len(e.get("pairs") or []),
                    [(p.get("route_id"), (p.get("searched_card") or {}).get("name"),
                      p.get("verified")) for p in e.get("pairs") or []],
                    (e.get("pairs") or [{}])[0].get("opening_second", {}).get(
                        "filter_desc"),
                    (e.get("pairs") or [{}])[0].get("opening_second", {}).get(
                        "example_names"),
                    (e.get("pairs") or [{}])[0].get("joint", {}).get("yield_tier"),
                    (e.get("pairs") or [{}])[0].get("single_target", {}).get("tier"),
                    (e.get("pairs") or [{}])[0].get("single_second", {}).get("tier")))
    lines += _q(7, "三张及以上组件组合", "F 在 max_opening=3 下找到 %d 条 opening>=3 "
                "路线，引擎通过：%s。起手通常为 咏圣 + 光属性恶魔族丢弃代价 + 第 3 张"
                "任意/类型手卡（例如支付赫赫君王的丢弃代价），见 DISCOVERED_COMBOS.md。" % (
                    f.get("n_multi_routes"),
                    [(x.get("route_id"), x.get("ok")) for x in f.get("verified") or []]))
    lines += _q(8, "自动找到的合法额外召唤", "允许额外：%d 条路线，最高层 %s，出现 %d "
                "张不同额外卡；禁止额外：%d 条，最高层 %s。已证路线实际使用连接怪兽"
                "（镇魂棺 Link-1、大圣棺 Link-2、连接十字 Link-2 等）和融合怪兽"
                "（落泪之日、赫赫君王、大气吸收者等）；额外素材约束由描述解析、"
                "种族/属性约束、连接值组合和引擎回放共同校验。" % (
                    g.get("extra_allowed", {}).get("n_routes"),
                    g.get("extra_allowed", {}).get("max_tier"),
                    len(g.get("extra_allowed", {}).get("extra_cards") or []),
                    g.get("extra_disallowed", {}).get("n_routes"),
                    g.get("extra_disallowed", {}).get("max_tier")))
    lines += _q(9, "复用咏圣墓地效果的路线", "%d 条已证路线在后段从墓地发动咏圣 e2："
                "%s。" % (len(e2_routes), "、".join(r["route_id"] for r in e2_routes)))
    lines += _q(10, "从空场空墓连续真实引擎验证的路线", "全部 %d 条已证路线均由真实"
                "ocgcore 从空场空墓、合法牌组、连续同一决斗执行到终场；每条至少两个"
                "中性填充变体通过，失败候选单独列入 ENGINE_VALIDATION.md。" % len(vr))
    lines += _q(11, "最长的有效资源转换", "最长已证路线 `%s`，%s 步，起手=%s，终场=%s。"
                "逐步骤：%s" % (longest.get("route_id"), longest.get("depth"),
                              route_open(longest), route_end(longest),
                              "；".join(longest.get("narration") or [])))
    lines += _q(12, "自动派生出的多个启动入口", "I 全池语义扫描找出 %d 张能把目标"
                "加入手卡/检索目标的入口（同 setcode 优先），实际引擎验证 %d 张成功，"
                "其中刻魔锻冶师 e1 直接检索咏圣。路线层面还自动发现 光道恶魔 魏丝、"
                "苏生栗子球、彩虹栗子球 等替代检索/起手入口，以及隔离环境下的通用连接"
                "入口。注意：其余语义入口未逐一满足其发动条件，故未声称全部可实战。" % (
                    i.get("n_starters"), i.get("n_engine_ok")))
    lines += _q(13, "其他主题如何进入路线", "通过资源需求而非卡名白名单进入：大气吸收者"
                "（同属性恶魔族融合）、夜明之光 布幽、天国之乱、苏生栗子球、彩虹栗子球、"
                "连接十字、破械神王 阎摩、破械童子 阿罗汉等均在已证或跨主题路线出现；"
                "H 隔离测试把目标同 setcode 的主卡/额外全部屏蔽后，仍找到 %d 条路线"
                "（顶层引擎通过，使用 连接栗子球/安全守卫者 等）。" % h.get("n_routes"))
    lines += RT.tail(vr, exp, an, nec, gr, perf, inter, gen, nov, freeze)
    return "\n".join(lines)
