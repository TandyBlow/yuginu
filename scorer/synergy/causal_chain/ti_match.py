"""ti_match — 由 causal_chain.py 拆出"""

from typing import Optional, List
from dataclasses import dataclass, field

from model.card import Card, AtomEffect, TriggerCondition, ClosedLoop, LoopEdge, ROW_MAIN, iter_effect_groups, iter_effect_groups_full, meta_value, get_trigger_condition
from utils import clamp
from registry.atom_catalog import ATOM_TO_EVENTS

@dataclass
class TiMatchResult:
    """§5.9.2: check_ti_match 的返回类型

    封装TI匹配结果，含匹配标记与触发概率。
    """
    is_match: bool = False
    probability: float = 0.0
    discount: float = 1.0

    def __bool__(self):
        return self.is_match


def check_ti_match(atom: AtomEffect, other_card: Card, source_card: Optional[Card] = None) -> TiMatchResult:
    """
    检查atom的产出事件是否可触发other_card的任一效果。

    使用TI匹配表（§5.2 atom_matches_trigger）判断卡间因果。
    遍历atom产出的事件，在other_card的effects中查找匹配的trigger_condition。

    §5.9.2 闭环scope验证：若other_card的触发条件含 TRIGGER_SOURCE_SCOPE，
    则触发源卡（source_card，即atom所属的C）必须满足该scope，否则不构成因果边。
    泛用监听者（纯爱妖精"纯爱妖精怪兽被特召时"）不再与任意特召卡连边。

    Args:
        atom: C的产出原子
        other_card: 目标卡X
        source_card: 触发源卡C（atom所属卡），用于TRIGGER_SOURCE_SCOPE验证

    Returns:
        TiMatchResult: 含 is_match (是否匹配)、probability (触发概率)、
                       discount (listener specificity折扣, ∈[0.35,1.0])
    """
    events = ATOM_TO_EVENTS.get(atom.type or "", [])
    if not events:
        return TiMatchResult(is_match=False, probability=0.0)

    for event in events:
        for m, full, _ in iter_effect_groups_full(other_card, ROW_MAIN):
            tc_cond = get_trigger_condition(full)
            tc_name = tc_cond.name
            if tc_name == event:
                # §2.4.2 / §5.9.2 TRIGGER_SOURCE_SCOPE：触发源卡C须满足X的scope约束
                tc = getattr(m, 'trigger_constraint', None)
                if source_card is not None and tc and getattr(tc, 'constraint_type', '') == 'TRIGGER_SOURCE_SCOPE' and tc.scope:
                    from scoring.syn._scope_match import _trigger_source_scope_matches
                    if not _trigger_source_scope_matches(source_card, tc.scope):
                        continue
                # ── listener_specificity 折扣（跟 TI 一致的逻辑）──
                # 泛用 ON_SUMMON/ON_SPECIAL_SUMMON 监听者（无 scope）→ ×0.35
                # 有 scope 约束的监听者 → ×0.51~0.85
                # 固有特异触发 → ×0.87~1.0
                from scoring.syn._ti_matching import _get_listener_specificity_discount
                discount = _get_listener_specificity_discount(tc_name, tc)

                # 估算触发概率
                if meta_value(full, 'MANDATORY', False):
                    prob = 1.0
                elif tc_cond in (
                    TriggerCondition.IGNITION,
                    TriggerCondition.IGNITION_FROM_HAND,
                    TriggerCondition.IGNITION_FROM_PENDULUM_ZONE,
                    TriggerCondition.CONDITIONAL_IGNITION_FROM_HAND,
                    TriggerCondition.CONDITIONAL_IGNITION_FROM_GY,
                    TriggerCondition.CONDITIONAL_IGNITION_FROM_HAND_GY,
                    TriggerCondition.CONDITIONAL_IGNITION_FROM_BANISH,
                ):
                    prob = 0.8
                elif meta_value(full, 'SPELL_SPEED', 1) >= 2:
                    eff_text = (m.effect_text or '') + (m.condition_text or '')
                    if '对方' in eff_text:
                        prob = 0.6 if '回合' in eff_text else 0.7
                    else:
                        prob = 0.7
                else:
                    prob = 0.5
                return TiMatchResult(is_match=True, probability=prob, discount=discount)

    return TiMatchResult(is_match=False, probability=0.0)


def calculate_pairwise_ti(card1: Card, card2: Card) -> float:
    """
    计算card1的产出事件对card2的触发价值（TI值）。

    遍历card1的所有effect/atom，对每个能成功匹配card2触发条件的atom，
    累计其base_value × 触发概率。
    """
    total_ti = 0.0
    for _, atoms in iter_effect_groups(card1, ROW_MAIN):
        for atom in atoms:
            if atom.is_meta:
                continue  # 元数据原子（TRIGGER）不是 TI 产出方
            match = check_ti_match(atom, card2)
            if match and match.probability > 0:
                atom_value = abs(atom.base_value) if atom.base_value != 0.0 else 0.5
                total_ti += atom_value * match.probability
    return total_ti


def calculate_card_ti_in_loop(card: Card, loop: ClosedLoop) -> float:
    """
    计算某张卡在闭环中的TI贡献值（§5.9.3）。

    返回 card.icp / loop_length，使得环中所有卡的贡献值之和
    等于 loop_base_value = Σ(ICP)/loop_length。
    这个值直接用于 position_bonus = Σ(contribution × 0.3) 的计算。

    Args:
        card: 环中的卡C
        loop: 包含C的闭环

    Returns:
        float: C的ICP贡献值 = card.icp / max(loop.loop_length, 1)
    """
    if card not in loop.cards:
        return 0.0
    return card.icp / max(loop.loop_length, 1)


def calculate_loop_bonus(loop: ClosedLoop, deck: List[Card]) -> float:
    """
    计算检测到的闭合循环的额外协同价值。

    环的涌现价值来自三个方面：
    (1) 位置溢价（position premium）：每张卡在闭环中的"不可替代性"
    (2) 闭合溢价（closure premium）：闭环带来的"无限资源"特性
    (3) 稳定性溢价（stability premium）：环对中断的鲁棒性

    Args:
        loop: 已检测到的闭环对象
        deck: 卡组D（用于归一化）

    Returns:
        float: 闭环的额外协同价值
    """
    # 1. 环的基础价值 = 环中所有卡的ICP加权和 / 环长（§5.9.3）
    loop_base_value = sum(card.icp for card in loop.cards) / max(loop.loop_length, 1)

    # 2. 位置溢价：每张卡在环中的贡献 = card.icp / loop_length（§5.9.3）
    #    Σ(card_ti_contribution) = loop_base_value, 所以 position_bonus = loop_base_value × 0.3
    position_bonus = 0.0
    for card in loop.cards:
        card_ti_contribution = calculate_card_ti_in_loop(card, loop)
        position_bonus += card_ti_contribution * 0.3  # 位置溢价系数

    # 3. 闭合溢价：环闭合带来的"无限资源"涌现
    if loop.resource_conservation >= 0.7:  # 高度资源守恒
        closure_premium = loop_base_value * 0.15
    elif loop.resource_conservation >= 0.5:
        closure_premium = loop_base_value * 0.08
    else:
        closure_premium = 0.0

    # 4. 稳定性溢价：环的鲁棒性
    #    loop_stability = 1 - 对手能打断环的概率
    #    对手能打断环 = 在对手回合有一个可被去除的薄弱节点
    stability_premium = loop.loop_stability * loop_base_value * 0.05

    # 5. 总loop bonus
    loop_bonus = position_bonus + closure_premium + stability_premium

    # 6. 归一化到大卡组
    loop_bonus /= max(len(deck), 1)

    return loop_bonus
