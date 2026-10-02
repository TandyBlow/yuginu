"""_cost — 由 _quality_cost.py 二次拆出"""

from model.card import (
    Card, CostAtom, ROW_MAIN, ROW_PENDULUM,
    iter_effect_groups, iter_effect_groups_full, meta_value, declaration_payload,
)
from ._deck_cost_earn import cost_deck_earn_value


_COST_PENALTIES = {
        # §3.2.2 成本基准表（L5885-5924）：COST_DISCARD=-2.5, COST_TRIBUTE=-2.0
        "COST_TRIBUTE": -2.0, "COST_DISCARD": -2.5,
        # §3.2.2 L5885-5890: 丢弃限定子类型
        "COST_DISCARD_SPECIFIC": -3.0, "COST_DISCARD_WITH_ATTRIBUTE": -2.8,
        "COST_DISCARD_WITH_RACE": -2.8, "COST_DISCARD_WITH_ARCHETYPE": -2.9,
        "COST_DISCARD_WITH_TYPE": -2.7,
        "COST_SEND_TO_GY": -1.0,
        "COST_BANISH": -1.5, "COST_LP": -0.0005, "COST_DETACH_XYZ_MATERIAL": -0.8,
        "COST_RETURN_TO_HAND": -1.2,
        "COST_BANISH_FROM_HAND": -1.8, "COST_TRIBUTE_SELF": -1.0,
        "COST_DESTROY_OWN": -1.2, "COST_REMOVE_COUNTERS": -0.3,
        "COST_BANISH_SELF": -2.0,
        # P49-FIX-6: COST_BANISH_SELF按来源位置区分
        "COST_BANISH_SELF_FROM_FIELD": -3.0,  # 从场上除外（活跃资源损失）
        "COST_BANISH_SELF_FROM_GY": -1.5,     # 从墓地除外（死资源→机会成本低）
        # P30-GAP-3: COST_DETACH_XYZ_MATERIAL_MULTI「任意数量」期望策略估值
        # §3.2.2 L5911: -0.8×N（N由parser期望模型给出，默认quantity=2）
        "COST_DETACH_XYZ_MATERIAL_MULTI": -0.8,
        # P52-FIX-1: 新cost类型
        "COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY": -2.0,
        # P53-ARCH-6: 阈值收敛cost
        "COST_TRIBUTE_THRESHOLD": -2.0,  # 每单位期望解放的基础值
        # P45-GAP-4: 可变解放cost（等级合计解放，quantity=N_expected）
        "COST_TRIBUTE_VARIABLE": -2.0,   # 每单位期望解放的基础值，×quantity=N_expected
        # P50-FIX-8: 从卡组除外指定卡名
        "COST_BANISH_FROM_DECK_NAMED": -3.5,
        # cost动词模式表: COST_SELF_LP_HALF / COST_SEND_SELF_TO_GY / COST_SEND_SELF_TO_GY_FROM_HAND
        "COST_SELF_LP_HALF": -4.0,             # 基本分变成一半
        "COST_SEND_SELF_TO_GY": -2.5,            # 把场上的这张卡送去墓地（spec §3.2.2）
        "COST_SEND_SELF_TO_GY_FROM_HAND": -2.0,  # 把手卡的这张卡送去墓地
        # P59新增·素材消耗成本（融合/同调/超量/链接素材）
        # 每消耗1只场上怪兽作为融合/同调/链接素材 → -1.5
        "COST_FUSION_MATERIAL_FIELD": -1.5,
        "COST_SYNCHRO_MATERIAL_FIELD": -1.5,
        "COST_LINK_MATERIAL_FIELD": -1.5,
        # 每消耗1只手上怪兽作为融合素材 → -2.0（类似丢弃但融合作战是资源转化非纯亏）
        "COST_FUSION_MATERIAL_HAND": -2.0,
        "COST_SYNCHRO_MATERIAL_HAND": -2.0,
        # 超量素材消耗 → -1.0（素材叠在下方可再利用，代价更小）
        "COST_XYZ_MATERIAL_FIELD": -1.0,
        # 从卡组取素材 → 素材消耗扣分（§3.2.2 L5914: -1.0）
        "COST_FUSION_MATERIAL_DECK": -1.0,
        # COST_REVEAL_WITH_ATTRIBUTE: 观看不消耗卡，仅损失手卡信息 → 轻惩罚
        # availability（卡组有无该属性怪兽）由 ACC 卡组约束 / EFF 闸门处理
        "COST_REVEAL_WITH_ATTRIBUTE": -0.5,
        # 2026-10-02 全池完整性: 卡组顶N张里侧除外（强欲而贪欲之壶型）——固定"卡组资源损耗"
        # 卡差，不按张数线性计（随机+里侧：不可再利用、不触发墓地效果，10张是标准设计非10倍代价）
        "COST_BANISH_DECK_TOP": -1.0,
}


def _calculate_cost_penalty(cost: CostAtom, card: Card = None, deck: list[Card] = None) -> float:
    """cost 的带符号卡差（card-advantage）——EFF 分子消费。

    cost_effective = base_penalty × (1 + condition_rarity_penalty) × (1 - synergy_rebate) × threshold...
    availability（deckbuilding/gameplay）供不供得起的信号不在此处，由 calculate_efficiency 的 _has_unpayable_cost 收益闸门处理。

    从卡组送墓/除外类cost：走±1规则（候选卡有墓地/除外效果→+1，否则-1），不走下式。
    """
    deck_earn = cost_deck_earn_value(cost, card, deck)
    if deck_earn is not None:
        return deck_earn
    base = _COST_PENALTIES.get(cost.type, -0.5)
    if cost.type == "COST_LP":
        return base * cost.quantity  # LP cost = 每1000点扣0.5 (按spec §3.2.2)
    if cost.type == "COST_BANISH_DECK_TOP":
        return base  # 卡组顶里侧除外不×张数（见 _COST_PENALTIES 注）

    effective = base * cost.quantity
    # condition_rarity_penalty反映"需前置条件"vs"手卡随时可付"的差异
    effective *= (1.0 + cost.condition_rarity_penalty)
    # synergy_rebate反映"cost可触发D中其他卡的TI价值"
    # P52-ARCH-4: cost_as_effect时cap=1.0（使synergy_rebate≥0.80~1.0完整生效）
    rebate_cap = 1.0 if cost.cost_as_effect_flag else 0.40
    effective *= (1.0 - min(cost.synergy_rebate, rebate_cap))
    # P53-ARCH-6: 阈值收敛cost
    if cost.threshold_converge is not None:
        tc = cost.threshold_converge
        effective *= tc.N_expected  # 期望解放数量倍乘
        # P53-ARCH-6-SPEC: converge_factor 收敛难度修正
        from utils import converge_factor_for_threshold
        effective *= converge_factor_for_threshold(tc.threshold_value)
    # P52-FIX-1: COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY细粒度修正
    # 表侧表示限定→额外×1.15（里侧卡不可用）
    # 永续魔法或者永续陷阱限定→额外×1.12（仅永续类型）
    if cost.type == "COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY":
        for sc in cost.scope_constraints:
            if sc.scope_type == "BATTLE_POSITION" and sc.value == "FACEUP":
                effective *= 1.15
            if sc.scope_type == "CARD_TYPE" and sc.value in ("CONTINUOUS_ST", "CONTINUOUS_SPELL", "CONTINUOUS_TRAP"):
                effective *= 1.12

    # P50-FIX-8: COST_BANISH_FROM_DECK_NAMED指定卡名→确定性损失
    # 若scope为指定卡名（EXACT_NAME），且D中仅1张→永久不可逆损失
    # condition_rarity_penalty=0.40已经包含在cost构建中，此处额外处理确定性损失
    if cost.type == "COST_BANISH_FROM_DECK_NAMED":
        if cost.scope and cost.scope.scope_type == "EXACT_NAME":
            # 指定卡名的除外→永久性不可逆损失（card被除外后不可再用）
            effective *= 1.25  # 额外确定性损失惩罚

    return effective


def _sum_cost_card_advantage(card: Card, deck: list[Card] | None = None) -> float:
    """EFF 分子 cost 卡差 = Σ signed cost card-advantage（有符号，当前数据多为负）。

    与旧 icp_cost_total 同口径：ROW_MAIN + ROW_PENDULUM，跳过声明/召唤规则/自肃限制效果。
    供不供得起的信号不在此求和，由 calculate_efficiency 的 _has_unpayable_cost 收益闸门处理。
    """
    total = 0.0
    # 2026-08-13 迁移：排除列表删除——SUMMON_RULE/USE_RESTRICTION/RITUAL_CONDITION/
    # NAME_TREATED_AS_* 已迁为 ceffects[0] 声明原子，parser 不再生成 row1 效果。
    for row in (ROW_MAIN, ROW_PENDULUM):
        for _, full, _ in iter_effect_groups_full(card, row):
            for cost in meta_value(full, 'COSTS', []):
                total += _calculate_cost_penalty(cost, card, deck)
    return total


def _has_unpayable_cost(card: Card) -> bool:
    """是否有真正付不起的 cost（指名/带 scope cost 在 D 中缺席 → deckbuilding_availability == 0.0）。

    语义（框架裁决）：付不起 ≠ 成本更大，付不起 = 效果发不出来 = 价值归零。
    deckbuilding_availability 在 score_card 前奏里已按 D 实算（指名卡计数 / scope 供给计数），
    仅当所需卡/scope 目标在 D 中 0 张时为 0.0；其余 cost 解析期即 ≥0.33，不受此闸门影响。
    """
    for row in (ROW_MAIN, ROW_PENDULUM):
        for _, full, _ in iter_effect_groups_full(card, row):
            for cost in meta_value(full, 'COSTS', []):
                if cost.deckbuilding_availability <= 0.0:
                    return True
    return False


# ===== 共享资源池竞争（P30 ISSUE-1） =====


def estimate_db_delta_from_ss_upgrade(X: Card) -> float:
    """§5.10 spec: 评估卡X因spell_speed从SS1升级到SS2产生的DB增量

    X的每个SS1效果→临时变为SS2，在DB维度上产生增量。
    增量 = Σ(效果原子base_value) × 0.3（speed_mult从1.0→1.3）。
    """
    total_delta = 0.0
    from ._meta_value import effect_can_be_useful_in_opponent_turn  # lazy: 避 _quality_cost↔_meta_value 环
    for m, full, atoms in iter_effect_groups_full(X, ROW_MAIN):
        if meta_value(full, 'SPELL_SPEED', 1) == 1 and effect_can_be_useful_in_opponent_turn(full):
            icp_before = sum(a.base_value for a in atoms if not a.is_multiplier)
            total_delta += icp_before * 0.3
    return total_delta


def estimate_vul_improvement(X: Card, meta: dict) -> float:
    """§5.10 spec: 评估卡X获得保护后VUL降低带来的价值提升

    VUL改善 = min(3.5, 1.5 + ATK/2000 + level/6)
    """
    atk = X.catk or 1500
    level = X.clevel or 4
    vul_delta = min(3.5, 1.5 + atk / 2000.0 + level / 6.0)
    return vul_delta


def estimate_combat_value_gain(C: Card, X: Card, meta: dict) -> float:
    """§5.10 spec: 评估卡X因ATK/DEF光环提升的战斗价值增量

    战斗价值增量 = ATK_bonus / 2000.0
    从C的 META_ATK_AURA_VALUE 声明原子读ATK上升数值，默认500。
    """
    atk_bonus = 500
    _ab = declaration_payload(C, 'META_ATK_AURA_VALUE')
    if _ab is not None:
        atk_bonus = int(_ab)
    return atk_bonus / 2000.0


# ===== P54-FIX-5: 共享OPT max聚合调整 =====

# ===== 共享OPT检测辅助函数（§2.5 spec对齐） =====
