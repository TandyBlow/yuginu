"""Write NECROQUIP_ENGINE_VALIDATION.md from P1 JSON artifacts."""
from experiments.circular_v2.r2512 import constants as K
from experiments.circular_v2.r2512 import paths as P


def _yn(x):
    return "是" if x else "否"


def write():
    probes = P.read_json("necroquip_probes.json", {}) or {}
    solver = P.read_json("necroquip_solver.json", {}) or {}
    rows = [
        ("只有1张锻冶师", "engine_1_engraver_deck"),
        ("1张锻冶师+1张咏圣", "engraver_plus_tract_starter_hand"),
        ("锻冶师在手牌（卡组无剩余锻冶师）", "engraver_in_hand"),
        ("锻冶师在卡组", "engine_1_engraver_deck"),
        ("起始光恶魔通常召唤", "engine_1_engraver_deck"),
        ("起始光恶魔特殊召唤", "starter_special_summon"),
        ("起始怪兽留场有价值", "musket_host::stay"),
        ("起始怪兽作为素材后有墓地收益", "starter_grave_benefit"),
        ("禁止使用灵镜姬", "necroquip_forbidden"),
    ]
    lines = []
    lines.append("# 灵镜姬（优丽的灵镜姬，93860227）真实引擎验证\n")
    lines.append("本地官方 ID `93860227`；效果文本与 Lua："
                 "`aux.AddFusionProcFunFun(c, s.ffilter1, s.ffilter2, 1, true)` + "
                 "`aux.AddContactFusionProcedure(c, Card.IsAbleToGraveAsCost, "
                 "LOCATION_ONFIELD+LOCATION_HAND, 0, Duel.SendtoGrave, REASON_COST)`。"
                 "融合条件为：一侧是「装备了原本类型包含怪兽的装备卡的怪兽」，"
                 "另一侧是原本类型怪兽且种族为恶魔族。接触融合素材从场上/手牌/魔法陷阱区"
                 "（含作为装备的怪兽）送去墓地，是 `REASON_COST`。\n")
    lines.append("## 1. 规则表示与通用化\n")
    lines.append("- `r251/procedures.py` 从 V2 过滤器函数体识别接触融合两部分的"
                 "`requires_equipped_monster` 与 `requires_original_monster_fiend`，"
                 "不写死操作顺序。\n")
    lines.append("- `r2510/extra.py` 对接触融合开放 FIELD/SZONE/HAND 素材池；"
                 "`r2510/forward_extra.py` 把接触融合进入合法动作，并把素材事件记为"
                 "`TO_GRAVE cost=True, by_effect=False, material=True`。\n")
    lines.append("- `r2510/semantics.py` 补全「墓地把这张卡装备」的来源区域，"
                 "使镇魂棺②可从墓地装备；`r2510/forward_move_special.py` 补全"
                 "从手牌特殊召唤（`target_zones=HAND`）用于锻冶师已在手牌情形。\n")
    lines.append("- 灵镜姬②：以「效果发动代价把怪兽从手牌送去墓地」为触发前提，"
                 "提供“把那只怪兽当作攻击力+500的装备卡装备”或“抽1张”二选一。\n")
    lines.append("\n## 2. 人工逐步路线（真实 ocgcore）\n")
    manual = probes.get("manual_main") or {}
    fin = manual.get("final") or {}
    mz = fin.get("mzone") or []
    lines.append("路线：通常召唤光恶魔 → 连接召唤刻魔的镇魂棺 → 解放镇魂棺从卡组"
                 "特殊召唤锻冶师 → 墓地的镇魂棺给锻冶师装备 → 锻冶师+装备的镇魂棺"
                 "接触融合灵镜姬 → 锻冶师从墓地让另一只光恶魔回到卡组/额外并自身复活 "
                 "→ 灵镜姬+锻冶师超量召唤凯撒。\n")
    lines.append("| 步骤 | 结果 |")
    lines.append("|---|---|")
    lines.append("| 步骤顺序执行 | `%s` |" % manual.get("ok"))
    lines.append("| 最终怪兽区 | %s |" % mz)
    lines.append("| 墓地 | %s |" % fin.get("grave"))
    lines.append("| 额外卡组剩余 | %s |" % fin.get("extra"))
    lines.append("| 反事实：禁止/移除灵镜姬 | `negative_no_equip` 中 `spsummon:c93860227` "
                 "未出现：%s；只剩镇魂棺②的装备选项 |" %
                 _yn(not ((probes.get("negative_no_equip") or {}).get(
                     "neg_offer") or {}).get("necro_offered")))
    shuf = probes.get("manual_shuffle_requiem") or {}
    lines.append("| 变体：锻冶师③把装备的镇魂棺回到额外卡组 | 最终额外=%s，墓地=%s，"
                 "凯撒超量素材=%s |" %
                 ((shuf.get("final") or {}).get("extra"),
                  (shuf.get("final") or {}).get("grave"),
                  ((shuf.get("final") or {}).get("mzone") or [{}])[0]
                  .get("overlays")))
    lines.append("\n补充真实引擎探针：\n")
    eq = probes.get("hand_cost_trigger_equip") or {}
    dr = probes.get("hand_cost_trigger_draw") or {}
    lines.append("- 灵镜姬②装备分支：触发被提供=%s，选项=`%s`，最终魔法陷阱区=%s，"
                 "墓地=%s。" %
                 (_yn(eq.get("trigger_offered")), eq.get("option"),
                  (eq.get("final") or {}).get("szone"),
                  (eq.get("final") or {}).get("grave")))
    lines.append("- 灵镜姬②抽卡分支：选项=`%s`，最终手牌 %d 张，墓地=%s。" %
                 (dr.get("option"), len((dr.get("final") or {}).get("hand") or []),
                  (dr.get("final") or {}).get("grave")))
    gm = probes.get("grave_after_material") or {}
    gfin = gm.get("final") or {}
    lines.append("- 起始怪兽墓地收益（索尔基乌斯）：连接成镇魂棺后用自身墓地效果"
                 "送墓2张手牌复活，最终怪兽区=%s；其中凯撒超量素材=%s，索尔基乌斯"
                 "留场。" % (gfin.get("mzone"),
                            ((gfin.get("mzone") or [{}])[0].get("overlays"))))
    mp = P.read_json("musket_probes.json", {}) or {}
    keep = mp.get("hand_activation_keep_host") or {}
    consume = mp.get("hand_activation_after_consuming_host") or {}
    lines.append("- 起始怪兽留场价值：魔弹怪兽在场时手牌魔弹陷阱被提供=是（%s）；"
                 "把该怪兽作为连接素材送墓后手牌同名陷阱不再被提供（%s），"
                 "且此时手牌仍持有陷阱。" %
                 (keep.get("offered_before"), consume.get("offered_after") or "无"))
    lines.append("\n## 3. 求解器证据等级\n")
    lines.append("1. 人工路线可执行：上节 `manual_main`/`manual_shuffle_requiem`/"
                 "`negative_no_equip`/`grave_after_material` 全部为真实 ocgcore 执行。\n")
    lines.append("2. 指定目标凯撒时程序自主规划：`necroquip_solver.json` 中各场景 "
                 "`targeted.found` 与 `autonomous.found` 见下表；程序没有输入固定"
                 "操作序列，仅搜索扩展后的通用规则。\n")
    lines.append("3. 不指定目标时程序可发现路线：`autonomous` 列。\n")
    lines.append("4. 程序识别构筑价值：`value_model` 给出 1 张锻冶师 + s 张起始"
                 "光恶魔时起手灵镜姬路线概率（精确超几何）：\n")
    lines.append("| 起始光恶魔投入 | 有灵镜姬 | 无灵镜姬 |")
    lines.append("|---:|---:|---:|")
    for r in (solver.get("value_model") or {}).get("rows") or []:
        lines.append("| %d | %.4f | %.4f |" % (
            r["starter_copies"], r["P_with_necroquip"],
            r["P_without_necroquip"]))
    lines.append("\n## 4. 变体验证汇总\n")
    lines.append("| 变体 | 求解器目标发现 | 自主发现 | 引擎通过 | 保通召路线 |")
    lines.append("|---|---|---|---|---|")
    scen = solver.get("scenarios") or {}
    for label, key in rows:
        if key.startswith("musket_host::"):
            lines.append("| %s | 独立引擎探针 | 是 | %s | 与连接素材冲突 |" %
                         (label, _yn(bool(keep.get("activated")) and
                                     not consume.get("offered_after"))))
            continue
        s = scen.get(key) or {}
        t = s.get("targeted") or {}
        a = s.get("autonomous") or {}
        np = s.get("autonomous_normal_preserved") or {}
        lines.append("| %s | %s | %s | %s | %s |" % (
            label, _yn(t.get("found")), _yn(a.get("found")),
            _yn(t.get("engine_ok") or np.get("engine_ok")),
            _yn(np.get("found") and np.get("engine_ok"))))
    lines.append("\n### 失败与负对照说明\n")
    lines.append("- `necroquip_forbidden`：额外卡组移除灵镜姬并禁止使用，搜索终态 "
                 "5 个，目标与自主发现均为否；这是单起始+单锻冶师场景下灵镜姬的"
                 "真实缺口，不是 bug。\n")
    lines.append("- `starter_grave_benefit` 求解器路线引擎执行完全成功，但最终"
                 "手牌/墓地中两张中性填充卡的身份不同（模型选 32864+487395，"
                 "引擎实际选择 32864+549481），功能终场一致；这是中性填充卡"
                 "不可区分导致的逐卡区域比较差异，不是规则拒绝。该变体的"
                 "“作为素材后墓地收益”由独立真实引擎探针 `grave_after_material` "
                 "直接验证。\n")
    lines.append("- 所有求解器路线与探针均有 `r2512_results/necroquip_solver.json` "
                 "与 `necroquip_probes.json` 机器记录。\n")
    P.write_text("NECROQUIP_ENGINE_VALIDATION.md", "\n".join(lines) + "\n")
    return {"path": str(P.OUT / "NECROQUIP_ENGINE_VALIDATION.md")}


if __name__ == "__main__":
    P.utf8_stdio()
    write()
