"""Generate R25.11.1 deliverable reports (part 2)."""
import json

from experiments.circular_v2.r25111 import paths as P


def W(name, lines):
    P.write_text(name, "\n".join(lines) + "\n")


def J(name, default=None):
    return P.read_json(name, default)


def _gmap(goals):
    return {g["label"]: g for g in goals}


def _top(g):
    return (g.get("top") or [{}])[0]


def _steps(t):
    return " -> ".join(
        "%s:%s%s%s" % (
            s[0], s[1],
            (":" + str(s[2])) if len(s) > 2 and s[2] else "",
            ("(" + ",".join(str(x) for x in (s[4] or s[5] or [])) + ")")
            if (len(s) > 5 and (s[4] or s[5])) else "")
        for s in (t.get("steps") or []))


def run():
    disc = J("discovery_results.json") or {}
    probes = J("terminal_probes.json") or {}
    cross = J("cross_archetype_targets.json") or {}
    reopt = J("count_reopt_old_arrays.json") or {}
    goals = disc.get("goals") or []
    singles = disc.get("singles") or []
    gm = _gmap(goals)
    ca = probes.get("caesar") or {}
    eq = probes.get("equip") or {}

    # HUMAN_COMBO_ACCEPTANCE
    hl = ["# 外部验收 H1–H8（R25.11.1 P12）", "",
          "- 冻结目录 `r25111_acceptance/acceptance_cases.json` "
          "(sha256 c3df662a..., README f00795f6...)，生产搜索模块未导入。",
          "- 本轮为程序自主求解+引擎复验结果；H8 扰动矩阵未执行。", ""]
    for lab in ("H1_eng_2lvl6", "H2_eng_caesar", "H3_eng_desirae_equip",
                "H4_tract_desirae_equip", "H5_lurrie_desirae_equip",
                "H6_lacrima_caesar", "H6_lacrima_desirae_equip",
                "H7_tract_unchained", "H7_tract_desirae_equip"):
        g = gm.get(lab)
        if not g:
            hl.append("- %s: 未运行" % lab)
            continue
        t = _top(g)
        hl.append("- %s: goal_met=%s, n_goal_states=%s, n_routes=%s, "
                  "engine_verify=%s" % (
                      lab, g.get("goal_met"), g.get("n_goal_states"),
                      g.get("n_routes"),
                      [(v.get("ok"), v.get("executed"),
                        v.get("zones_match")) for v in g.get("verifies") or []]))
        if t.get("steps"):
            hl.append("  - 路线: %s" % _steps(t))
            hl.append("  - 终场: field=%s szone=%s equips=%s xyz_mats=%s "
                      "legal=%s static=%s cond=%s" % (
                          t.get("field"), t.get("szone"), t.get("equips"),
                          t.get("xyz_mats"), t.get("legal_units"),
                          t.get("static_units"), t.get("cond_units")))
    hl += ["", "## 冲突记录", "",
           "- 任务书 H3 称赫赫君王可“同时无效两张表侧卡、同回合再发动受限”；"
           "本地 cards.cdb/Lua 的 11464648 没有无效类效果，仅有融合召唤送墓、"
           "装备时不受非刻魔效果影响、送墓回收。保留该冲突，不伪造验收成功。",
           "- H8 扰动（禁止组件/改投入/预抽检索目标/禁通召/加入光恶魔/改额外区/"
           "换素材/加干扰/改槽位）未完整执行；已有单卡禁通召与装备破坏探针"
           "作为部分扰动证据；赫赫君王送墓回收效果未做引擎探针。", ""]
    W("HUMAN_COMBO_ACCEPTANCE.md", hl)

    # AUTONOMOUS_REDISCOVERY
    al = ["# 自主重新发现（R25.11.1 P4/P12）", "",
          "- 运行时长 %.2fs；牌组使用通用 7 组件×3 + 6 张额外候选，"
          "手牌=起始卡+4填充；未读取验收答案文件。" % disc.get("seconds", 0),
          "- 单卡无目标探测（正常/禁通召）与目标导向 H 案例分开保存。",
          "", "## 无目标单卡探测（top route by route_score，非完整帕累托前沿）", ""]
    for s in singles:
        t = _top(s)
        al.append("- %s: status=%s, n_routes=%s, goal=%s, verify=%s" % (
            s["label"], s["status"], s["n_routes"], s.get("goal_met"),
            [(v.get("ok"), v.get("executed"), v.get("zones_match"))
             for v in s.get("verifies") or []]))
        if t.get("steps"):
            al.append("  - steps: %s" % _steps(t))
            al.append("  - field=%s szone=%s normal_used=%s legal=%s cond=%s"
                      % (t.get("field"), t.get("szone"),
                         t.get("normal_used"), t.get("legal_units"),
                         t.get("cond_units")))
    al += ["", "## 目标导向发现（自主求解，不提供路线）", ""]
    for g in goals:
        al.append("- %s: goal=%s states=%s routes=%s" % (
            g["label"], g["goal_met"], g["n_goal_states"], g["n_routes"]))
    al += ["", "## 限制",
           "- 只保存按 route_score 排序的最高路线与状态计数；未保存完整"
           "非支配终场集合；探索预算 depth=12/expansions=1400，H5/H6 的"
           "goal=false 是预算内未找到而非证明不存在。", ""]
    W("AUTONOMOUS_REDISCOVERY.md", al)

    # CROSS_ARCHETYPE_DISCOVERY
    cl = ["# 跨主题发现（R25.11.1 P5/P6）", "",
          "- 大气吸收者 e1 送墓过滤枚举（全池 DECK）: %s 个恶魔族; "
          "%s 有墓地触发动作; %s 与送墓效果兼容; %s 带可分类标签。" % (
              cross.get("n_deck_fiends_matching"),
              cross.get("n_with_grave_trigger_action"),
              cross.get("n_compatible_on_deck_effect_send"),
              cross.get("n_compatible_with_classified_tags")),
          "- 目标明细见 `cross_archetype_targets.json`；示例（取带标签前8）:"]
    tagged = [t for t in (cross.get("targets") or [])
              if any(a.get("tags") for a in t.get("grave_actions") or [])][:8]
    for t in tagged:
        acts = [a for a in t.get("grave_actions") or [] if a.get("tags")]
        cl.append("  - %s (%s): %s" % (
            t.get("name"), t.get("cid"),
            "; ".join("%s:%s" % (a.get("eid"), ",".join(a.get("tags") or []))
                      for a in acts)))
    g = gm.get("H7_tract_unchained")
    cl += ["", "## 破械移植目标发现", ""]
    if g:
        t = _top(g)
        cl.append("- H7_tract_unchained: goal=%s states=%s verify=%s" % (
            g.get("goal_met"), g.get("n_goal_states"),
            [(v.get("ok"), v.get("executed"), v.get("zones_match"))
             for v in g.get("verifies") or []]))
        cl.append("- 路线: %s" % _steps(t))
        cl.append("- 终场: field=%s legal=%s cond=%s" % (
            t.get("field"), t.get("legal_units"), t.get("cond_units")))
    if "H7_tract_desirae_equip" in gm:
        g2 = gm["H7_tract_desirae_equip"]
        cl.append("- 同牌组也可达装备赫赫君王: goal=%s states=%s" % (
            g2.get("goal_met"), g2.get("n_goal_states")))
    cl += ["", "## P5 额外卡组 X0–X3 状态", "",
           "- 未完成 X0–X3 系统对照。已观察: 新发现终场使用了旧固定额外"
           "（2463794,49867899,28143384,46640168×2）之外的两张卡 11464648 与"
           " 79559912；哪个槽位解锁哪个终场及主额外槽位竞争待重跑。", ""]
    W("CROSS_ARCHETYPE_DISCOVERY.md", cl)
    return {"ok": True}
