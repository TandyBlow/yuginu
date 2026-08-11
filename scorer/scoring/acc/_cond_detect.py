from model.card import get_trigger_condition, get_trigger_decl

"""_cond_detect — 由 acc.py 拆出"""


from typing import Dict, List, Optional, Set, Tuple

from model.card import Card, TriggerCondition, SummonOrigin, TriggerSubject, AmplificationConditionType, StapleCard, Lock, ROW_MAIN
from utils import clamp
import re
from ._cond_util import matches_card_type_str
from ._search_chain import check_search_chain_feasibility
from scoring.icp._cost import _base_cost_magnitude

def detect_cost_precondition(card: Card, deck: List[Card]) -> float:
    """
    ACC 统一 availability 分支（替代旧 4 个 per-type 特化分支，见 framework/decisions.md）。

    "卡组能否供得起 cost" 由 CostAtom 的 availability（deckbuilding × gameplay）驱动——
    deckbuilding_availability 在 score_card 前奏里已按 D 实算（指名卡计数 / scope 供给计数）。

    公式: penalty = Σ |base| × (1 − availability)
    返回: condition_discount ∈ [0.50, 1.0]，越小表示条件越苛刻。
    """
    if not deck:
        return 1.0
    precondition_penalty = 0.0

    for eff in card.ceffects[ROW_MAIN]:
        for cost in eff.costs:
            availability = cost.deckbuilding_availability * cost.gameplay_availability
            base_mag = abs(_base_cost_magnitude(cost))
            precondition_penalty += base_mag * (1.0 - availability)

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
        if get_trigger_decl(effect).trigger_constraint:
            tc = get_trigger_decl(effect).trigger_constraint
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
        if get_trigger_condition(effect) in event_dependency_map:
            atom_keyword, _label = event_dependency_map[get_trigger_condition(effect)]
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
