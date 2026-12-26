"""Generate player-facing Chinese deck guide."""
from .report_utils import counts_text, nm, route_end, route_open


def compose(vr, exp, an, nec, inter):
    plans = (an.get("plans") or {}).get("plans") or []
    multi = next((p for p in plans if p["plan"] == "多动点型"),
                 plans[0] if plans else {})
    compact = next((p for p in plans if p["plan"] == "紧凑型"),
                   plans[0] if plans else {})
    prim = vr[0] if vr else {}
    j = (inter.get("routes") or [{}])[0]
    b = exp.get("B_search_scan") or {}
    h = exp.get("H_isolation") or {}
    lines = ["# 给玩家的中文构筑指南：刻魔的咏圣资源递归构筑", "",
             "## 这套东西找到了什么", "",
             "- 起手核心：刻魔的咏圣(98567237) + 1 张光属性恶魔族手卡（实际可放宽为"
             "任意手卡，丢弃槽位用 strict 搜索可得到伪一卡路线）。",
             "- 主卡组件（多动点型，%d 张主牌 + %d 张任意填充）：%s；类别槽：%d 张"
             "「%s」。" % (
                 multi.get("main_specified"), multi.get("filler_cards"),
                 counts_text(multi.get("main_counts") or {}),
                 multi.get("category_count", 0),
                 multi.get("category_desc")),
             "- 额外卡组（%d 张）：%s。" % (
                 len(multi.get("extra_counts") or {}),
                 counts_text(multi.get("extra_counts") or {})),
             "- 紧凑型最小配置：%s；额外：%s，首路线起手覆盖率 %.3f%%；"
             "多动点型 3 张目标/3 张类别，覆盖率 %.3f%%。" % (
                 counts_text(compact.get("main_counts") or {}),
                 counts_text(compact.get("extra_counts") or {}),
                 (compact.get("opening_coverage_primary_route") or 0) * 100,
                 (multi.get("opening_coverage_primary_route") or 0) * 100), "",
             "## 每张卡为什么带", ""]
    why = {
        98567237: "目标卡：检索光属性恶魔族并丢弃 1 张手卡；墓地可除外自身融合召唤刻魔融合怪兽。",
        96576187: "检索目标/通常召唤的 1 星光属性恶魔族，用来连接召唤刻魔的镇魂棺；也可作为灰流丽后的备用入口。",
        28803166: "红泪：召唤/特召成功从卡组送刻魔卡进墓；本身是 1 星调整展开件。",
        60764609: "锻冶师：手卡送墓检索刻魔魔陷；墓地返回另一只光属性恶魔族可自我特殊召唤。",
        2463794: "镇魂棺：Link-1 光属性恶魔族，解放自身从卡组/手卡特召刻魔怪兽，是展开枢纽。",
        49867899: "大圣棺：Link-2 光属性恶魔族，支付墓地的怪兽回卡组/额外，从额外融合召唤恶魔族融合怪兽。",
        46640168: "落泪之日：融合怪兽；融合召唤成功可回收墓地/除外光属性恶魔族；墓地还能回收并烧血。",
        11464648: "赫赫君王：刻魔融合怪兽；融合召唤可丢手卡送墓光属性恶魔族，墓地回收其他刻魔卡。",
        28143384: "大气吸收者：同属性恶魔族融合，跨主题终端，能触发后续检索链。",
        19000848: "夜明之光 布幽：融合/检索链的中间件，配合天国之乱。",
        71593652: "天国之乱：终点手牌资源/阻抗组件。",
        78355370: "苏生栗子球：可替代的 1 星/低星光属性恶魔族检索与召唤点。",
        85243784: "连接十字：Link-2 通用连接怪兽，承接额外展开。",
    }
    for cid, text in why.items():
        lines.append("- **%s(%s)**：%s" % (nm(cid), cid, text))
    lines += ["", "## 怎么展开（一条真实引擎通过的主线）", "",
              "- 起手：%s" % route_open(prim),
              "- 步骤："]
    for step in prim.get("narration") or []:
        lines.append("  - %s" % step)
    lines += ["- 终场：%s" % route_end(prim),
              "- 说明：步骤来自程序生成并逐条真实 ocgcore 验证，不是人工抄写固定连招；"
              "起手任意部分缺失时搜索会自动改走其它已证路线。", "",
              "## 启动点、补点、废件、死抽", "",
              "- 启动：咏圣 + 可丢弃手卡；也可用刻印群魔的刻魔锻冶师检索咏圣作为上游入口。",
              "- 补点：光道恶魔 魏丝、苏生栗子球、彩虹栗子球（可被咏圣检索并通常召唤）；"
              "灰流丽无效咏圣后，起手额外有光道魏丝仍可继续完成终场。",
              "- 废件/死抽：%d 张合法检索目标里只有 %d 张手卡可用、%d 张墓地/丢弃可用；"
              "无用手卡只适合当丢弃代价（任意卡槽可放宽），不应硬凑检索目标。"
              "填充卡是中性通常怪兽，只用于满足 40 张，不算发现组件。" % (
                  b.get("n_checked", 0), b.get("n_usable_hand", 0),
                  b.get("n_usable_gy", 0)), "",
              "## 怕哪些手坑、哪些拦不住", ""]
    rows = j.get("probes") or []
    stopped = [x["name"] for x in rows if x.get("injected") and not x.get("ok")]
    survived = [x["name"] for x in rows if x.get("injected") and x.get("ok")]
    lines += ["- 原主线会被：%s 阻止。" % "、".join(stopped),
              "- 原主线不惧/未阻止：%s（不代表其他路线也不怕）。" % "、".join(survived),
              "- 增加光道恶魔 魏丝作为备用入口后，灰流丽无效咏圣 e1 仍可展开到终场"
              "（见 ENGINE_VALIDATION.md）。", "",
              "## 跨主题入口与意外配合", "",
              "- 大气吸收者/夜明之光 布幽/天国之乱线：利用光属性恶魔族融合与检索，"
              "不是刻魔本家，但被需求推导自动接入。",
              "- 隔离掉全部刻魔 setcode 卡后仍能找到 %d 条通用连接线（%s），说明"
              "光属性恶魔族/连接资源本身有独立价值。" % (
                  h.get("n_routes"),
                  "连接栗子球、安全守卫者、苏生栗子球 等"),
              "- 额外卡不是装饰：禁止额外时路线只剩 %d 条且最高收益层下降；"
              "连接/融合额外是达到终场的必要部分。" % (
                  (exp.get("G_extra") or {}).get("extra_disallowed", {}).get(
                      "n_routes", 0)), "",
              "## 注意", "",
              "- 5 套方案（紧凑/多动点/高上限/抗干扰/跨主题）是不同目标下的并列解，"
              "不是一个唯一最优卡组；高上限型包含较多额外与边缘组件，需结合环境取舍。",
              "- 社区常见度与外部环境（禁限卡、环境手坑）未纳入本次自动推导。"]
    return "\n".join(lines)
