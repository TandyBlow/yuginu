"""_cond_detect — 由 acc.py 拆出"""


from typing import Dict, List, Optional, Set, Tuple
from model.card import Card, TriggerCondition, SummonOrigin, TriggerSubject, AmplificationConditionType, StapleCard, Lock, ROW_MAIN
from utils import clamp
import re
from ._cond_util import _estimate_scope_density_in_D, matches_card_type_str
from ._search_chain import check_search_chain_feasibility

def detect_cost_precondition(card: Card, deck: List[Card]) -> float:
    """
    P52新增·FIX-7: 从C的cost原子中提取隐式前置条件（需场上存在特定卡才能支付cost），
    将cost的可实现性转化为ACC conditions折扣。

    spec §4 (ACC) P52-FIX-7 完整算法实现：
    - COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY: 按永续魔陷绝对数量分档
    - COST_TRIBUTE + scope: 按scope密度分档
    - COST_DESTROY_OWN + scope: 按scope密度分档
    - COST_TRIBUTE_THRESHOLD + scope: 同COST_TRIBUTE处理

    返回: condition_discount ∈ [0.50, 1.0]，越小表示条件越苛刻。
    """
    precondition_penalty = 0.0

    for eff in card.ceffects[ROW_MAIN]:
        for cost in eff.costs:
            if not cost.scope_constraints:
                continue

            # 模式1：COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY
            if cost.type == 'COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY':
                continuous_count = _count_cards_by_type(deck, {'CONTINUOUS_SPELL', 'CONTINUOUS_TRAP'})
                if continuous_count < 2:
                    precondition_penalty += 0.30
                elif continuous_count <= 5:
                    precondition_penalty += 0.15
                else:
                    precondition_penalty += 0.05

            # 模式2：COST_TRIBUTE + scope（需要场上存在特定怪兽）
            elif cost.type == 'COST_TRIBUTE':
                target_density = _estimate_scope_density_in_D(cost.scope_constraints, deck)
                if target_density < 0.05:
                    precondition_penalty += 0.25
                elif target_density < 0.15:
                    precondition_penalty += 0.10

            # 模式3：COST_DESTROY_OWN + scope
            elif cost.type == 'COST_DESTROY_OWN':
                target_density = _estimate_scope_density_in_D(cost.scope_constraints, deck)
                if target_density < 0.05:
                    precondition_penalty += 0.20

            # 模式4：COST_TRIBUTE_THRESHOLD + scope（阈值型解放）
            elif cost.type == 'COST_TRIBUTE_THRESHOLD':
                target_density = _estimate_scope_density_in_D(cost.scope_constraints, deck)
                if target_density < 0.05:
                    precondition_penalty += 0.25
                elif target_density < 0.15:
                    precondition_penalty += 0.10

    condition_discount = max(0.50, 1.0 - precondition_penalty)
    return condition_discount


def detect_cross_card_prerequisites(C: Card, D: List[Card]) -> Tuple[float, List[dict]]:
    """
    P44新增·GAP-5修复 — 跨卡前提依赖检测（cross_card_prerequisite_check）
    返回 (total_prereq_penalty, prerequisites)
    
    检测C的发动条件是否依赖D中存在特定类型的卡，返回prerequisites列表和总惩罚值。
    三类跨卡前提依赖：
    (1) GY_HAS_ARCHETYPE_CARDTYPE constraint → D中需有该字段+类型的卡
    (2) cost中的EXACT_NAME要求 → D中需有特定卡名的卡在场
    (3) event trigger dependency → D中需有能产生该事件的卡
    """
    prerequisites = []

    for effect in C.ceffects[ROW_MAIN]:
        # 类型1：检测GY_HAS_ARCHETYPE_CARDTYPE约束
        if effect.trigger_constraint:
            tc = effect.trigger_constraint
            if tc.constraint_type == 'GY_HAS_ARCHETYPE_CARDTYPE':
                if tc.scope:
                    archetype = getattr(tc.scope, 'value', '')
                    card_type = getattr(tc.scope, 'scope_type', '')
                    matching_cards = [
                        c for c in D
                        if archetype in c.carchetypes
                        and matches_card_type_str(c, card_type)
                    ]
                    if not matching_cards:
                        prerequisites.append({
                            'type': 'MISSING_PREREQUISITE_CARD',
                            'archetype': archetype,
                            'card_type': card_type,
                            'is_satisfiable': False,
                            'acc_penalty': -5.0  # 完全不可用
                        })
                    else:
                        # 粗略估算P(已送墓)
                        p_sent_to_gy = 0.5
                        min_isd = min(
                            (getattr(c, 'ISD', None) or getattr(c, '_calculated_isd', 5.0))
                            for c in matching_cards
                        ) if matching_cards else 0.0
                        if min_isd > 7.0:
                            p_sent_to_gy = 0.7
                        elif min_isd > 5.0:
                            p_sent_to_gy = 0.5
                        else:
                            p_sent_to_gy = 0.3
                        prerequisites.append({
                            'type': 'PREREQUISITE_CARD_IN_ZONE',
                            'archetype': archetype,
                            'card_type': card_type,
                            'matching_count': len(matching_cards),
                            'p_sent_to_gy': p_sent_to_gy,
                            'is_satisfiable': p_sent_to_gy > 0.1,
                            'acc_penalty': -(1.5 + (1.0 - p_sent_to_gy) * 2.5)
                        })

        # 类型2：检测cost中的EXACT_NAME要求（对方需要特定卡在场）
        for cost_atom in effect.costs:
            if hasattr(cost_atom, 'exact_name_targets'):
                for target_name in cost_atom.exact_name_targets:
                    matching = [c for c in D if c.cname == target_name]
                    if not matching:
                        prerequisites.append({
                            'type': 'MISSING_COST_TARGET',
                            'card_name': target_name,
                            'is_satisfiable': False,
                            'acc_penalty': -5.0
                        })
                    else:
                        prerequisites.append({
                            'type': 'COST_TARGET_EXISTS',
                            'card_name': target_name,
                            'matching_count': len(matching),
                            'is_satisfiable': True,
                            'acc_penalty': 0.0
                        })

        # 类型3：事件触发依赖 - 效果依赖于某事件，检查D中是否有对应能力
        event_dependency_map = {
            TriggerCondition.ON_SYNCHRO_SUMMON: ('SYNCHRO_SUMMON', '同调'),
            TriggerCondition.ON_FUSION_SUMMON: ('FUSION_SUMMON', '融合'),
            TriggerCondition.ON_XYZ_SUMMON: ('XYZ_SUMMON', '超量'),
            TriggerCondition.ON_LINK_SUMMON: ('LINK_SUMMON', '链接'),
            TriggerCondition.ON_RITUAL_SUMMON: ('RITUAL_SUMMON', '仪式'),
            TriggerCondition.ON_PENDULUM_SUMMON: ('PENDULUM_SUMMON', '灵摆'),
        }
        if effect.trigger_condition in event_dependency_map:
            atom_keyword, _label = event_dependency_map[effect.trigger_condition]
            producers = 0
            for c in D:
                if c.cname == C.cname:
                    continue
                for eff2 in c.ceffects[ROW_MAIN]:
                    for a in eff2.atoms:
                        if a.type and atom_keyword in a.type:
                            producers += 1
                            break
                    if producers:
                        break
            if producers == 0:
                prerequisites.append({
                    'type': 'MISSING_EVENT_PRODUCER',
                    'event_type': atom_keyword,
                    'is_satisfiable': False,
                    'acc_penalty': -3.0
                })

    # 跨卡依赖对ACC的修正
    total_prereq_penalty = float(sum(p['acc_penalty'] for p in prerequisites))
    # 此惩罚直接作用于COND扣分（与单卡自身的发动条件扣分叠加）
    return total_prereq_penalty, prerequisites
from probability_tables import ZONE_OCCUPANCY_PROBS
