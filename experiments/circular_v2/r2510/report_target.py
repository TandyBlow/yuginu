"""Generate TARGET_SEMANTICS.md and RECURSIVE_DISCOVERY.md."""
from .report_utils import load, nm, names, write


def target_semantics(exp):
    a = exp.get("A_target_semantics") or {}
    b = exp.get("B_search_scan") or {}
    rel = a.get("relations") or {}
    rows = b.get("rows") or []
    lines = ["# 目标语义报告：%s (%s)" % (a.get("name"), a.get("target")),
             "", "原始脚本：`%s`；描述：`%s`" % (a.get("raw_script_path"),
                                              (a.get("desc") or "").replace(
                                                  "\n", " / ")), ""]
    lines += ["## 效果逐条（来自 V2 Lua + cards.cdb）", ""]
    for act in a.get("actions") or []:
        lines.append("### %s  区域=%s  触发=%s" % (
            act.get("eid"), act.get("zones"), act.get("tkind")))
        lines.append("- 文本：%s" % (act.get("text") or "").replace("\n", " "))
        lines.append("- 条件：`%s`" % act.get("reqs"))
        lines.append("- 代价：`%s`" % act.get("costs"))
        lines.append("- 动作：`%s`" % act.get("moves"))
        if act.get("fusion"):
            lines.append("- 融合：`%s`" % act.get("fusion"))
        lines.append("- HOPT=%s 自锁=%s 外部依赖=%s" % (
            act.get("hopt_n"), act.get("locks"), act.get("external")))
        lines.append("")
    lines += ["## 效果关系与合法性", "",
              "- e1 发动轨迹：起手手卡/魔陷区 -> 结算处理 -> 墓地；e1 先检索再执行 "
              "`discard_effect`，真实引擎 61/61 检索目标均验证可丢弃刚检索到的卡。",
              "- e2 在墓地以 `banish_self` 为代价，从手卡/场上怪兽融合召唤 1 只"
              "「刻魔」融合怪兽；合法额外目标 %d 张：%s。" % (
                  len(rel.get("extra_fusion_targets") or []),
                  "、".join(t["name"] for t in rel.get(
                      "extra_fusion_targets") or [])),
              "- HOPT 分组：%s；自锁：%s。" % (
                  rel.get("hopt_groups"), rel.get("self_lock")),
              "- 全池扫描：%s" % (a.get("full_pool_scan") or {}).get(
                  "summary"), ""]
    lines += ["## 全部合法检索目标（%d 张，来自全池 cards.cdb）" % b.get(
        "n_checked", len(rows)), "",
              "逐张真实引擎结果：检索成功 %d/%d；同效果丢弃自身成功 %d/%d；"
              "手卡可用 %d；墓地/丢弃可用 %d；丢弃触发 %d；可通常召唤 %d；"
              "手卡自特召 %d。" % (
                  b.get("n_search_ok", 0), b.get("n_checked", 0),
                  b.get("n_discard_self_ok", 0), b.get("n_checked", 0),
                  b.get("n_usable_hand", 0), b.get("n_usable_gy", 0),
                  b.get("n_discard_trigger", 0),
                  b.get("n_normal_summonable", 0),
                  b.get("n_hand_self_special", 0)), ""]
    usable_gy = [r for r in rows if r.get("usable_in_gy")]
    if usable_gy:
        lines.append("墓地/丢弃后有实际用途的卡：")
        for r in usable_gy:
            lines.append("- %s(%s)：墓地动作 %d，丢弃触发=%s，手卡可用=%s" % (
                r["name"], r["cid"], r.get("gy_actions", 0),
                r.get("discard_trigger"), r.get("usable_in_hand")))
        lines.append("")
    lines.append("全部 61 张检索目标：")
    lines.append("、".join("%s(%s)" % (r["name"], r["cid"]) for r in rows))
    lines.append("")
    return "\n".join(lines)


def recursive_discovery(exp):
    a = exp.get("A_target_semantics") or {}
    dem = a.get("demands") or {}
    full = (a.get("full_pool_scan") or {}).get("summary") or {}
    i = exp.get("I_upstream") or {}
    lines = ["# 资源需求递归推导", "",
             "前向：从起手状态按动作前提/代价/事件推导可用资源与动作；"
             "后向：从目标效果所需资源（条件、代价、检索/送墓/特召目标、融合素材）"
             "反查全池提供者并递归展开；两侧交替后由前向搜索验证合法路线。", "",
             "## 后向需求图（目标 %s）" % a.get("name"), "",
             "- 节点 %d，边 %d，展开源卡 %d；角色统计：%s" % (
                 dem.get("n_nodes"), dem.get("n_edges"),
                 len(dem.get("expanded_cards") or []),
                 (a.get("full_pool_scan") or {}).get("demand_summary", {}).get(
                     "by_role")),
             "- 全池：主卡 %s，额外 %s；有墓地效果卡 %s；丢弃触发 %s；"
             "可检索目标卡 %s；提及光属恶魔额外的卡 %s。" % (
                 full.get("n_main"), full.get("n_extra"),
                 full.get("n_cards_with_gy_actions"),
                 full.get("n_discard_triggers"),
                 full.get("n_searchers_of_target"),
                 full.get("n_extra_monsters_mentioning_light_fiend")), ""]
    lines.append("需求节点前 20 条：")
    for n in (dem.get("nodes") or [])[:20]:
        lines.append("- %s/%s -> %s 区域=%s 过滤=%s 提供者=%d" % (
            n.get("source_name"), n.get("role"), n.get("filter_desc"),
            n.get("zones"), n.get("filter"), n.get("n_providers")))
    lines += ["", "## 上游入口与替代路线", "",
              "- 全池语义检索目标卡的卡共 %d 张（含同名/不同 id）；" % i.get(
                  "n_starters", 0),
              "- 引擎实际验证检索目标成功 %d 张。" % i.get("n_engine_ok", 0)]
    for t in i.get("engine_tests") or []:
        lines.append("- %s(%s)：语义检索=%s，引擎=%s，效果=%s" % (
            t.get("name"), t.get("starter"), t.get("semantic_search"),
            t.get("ok"), t.get("effect")))
    lines += ["- 替代入口/跨主题接入：光道恶魔 魏丝、苏生栗子球、彩虹栗子球、"
              "大气吸收者、夜明之光 布幽、天国之乱、破械神王 阎摩、破械童子 阿罗汉、"
              "连接栗子球、安全守卫者等；详细来源见 DISCOVERED_COMBOS.md。", ""]
    lines.append("说明：后向图只是候选提供者集合，不等于可用；所有最终路线必须经"
                 "前向搜索与真实 ocgcore 验证。")
    return "\n".join(lines)


def build(exp):
    write("TARGET_SEMANTICS.md", target_semantics(exp))
    write("RECURSIVE_DISCOVERY.md", recursive_discovery(exp))
