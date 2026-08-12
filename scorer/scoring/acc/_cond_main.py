from model.card import get_trigger_condition, get_trigger_decl

"""_cond_main — 由 acc.py 拆出"""


from typing import Dict, List, Optional, Set, Tuple

from model.card import Card, TriggerCondition, SummonOrigin, TriggerSubject, AmplificationConditionType, StapleCard, Lock, ROW_MAIN
from utils import clamp
import re
from ._cond_table import _calculate_cond_table_penalty
from ._cond_detect import detect_cost_precondition, detect_cross_card_prerequisites
from ._isd_small_b import _detect_implicit_zone_condition, tribute_ease
from ._isd_small_a import has_self_ss
from ._isd_calc import _calculate_isd

def _calculate_conditions(card: Card, deck: List[Card]) -> float:
    """条件约束扣分 — 效果发动所需的场上/墓地/手卡条件
    P52-FIX-7: cost_precondition_detection——cost隐式前置条件
    """
    base = 10.0

    # spec §4.3.1: 状态触发式发动条件的特殊处理 — 自身存在区域判定
    # 当trigger_condition属于CONDITIONAL_IGNITION_FROM_*系列时,
    # 按区域差异化扣分（取代旧的统一-1.5）
    for eff in card.ceffects[ROW_MAIN]:
        if get_trigger_condition(eff) == TriggerCondition.CONDITIONAL_IGNITION_FROM_HAND:
            pass  # 手卡存在 → 基础分无扣减（手卡是天然资源池）
        elif get_trigger_condition(eff) == TriggerCondition.CONDITIONAL_IGNITION_FROM_GY:
            base -= 0.5  # 墓地存在 → 需要先有办法把该卡送去墓地
        elif get_trigger_condition(eff) == TriggerCondition.CONDITIONAL_IGNITION_FROM_HAND_GY:
            pass  # 手卡·墓地均可 → 取最优区域（手卡=0，无扣减）
        elif get_trigger_condition(eff) == TriggerCondition.CONDITIONAL_IGNITION_FROM_BANISH:
            base -= 0.8  # 除外状态 → 需要先被除外，比墓地更难达成
        elif get_trigger_condition(eff) == TriggerCondition.CONDITIONAL_IGNITION_FROM_PENDULUM_ZONE:
            base -= 0.2  # 灵摆区存在 → 消耗一次灵摆放置机会但成本较低
        elif get_trigger_condition(eff) == TriggerCondition.ON_ACTIVATION_CONDITIONAL:
            base -= 1.5  # 魔陷带条件发动 — 非CONDITIONAL_IGNITION_FROM_*系列，保持原值

    # ===== PASSIVE/AUTO_APPLY效果前置出场方式条件扣分 =====
    # spec: "仪式召唤的这张卡在怪兽区域存在" → -1.0
    for eff in card.ceffects[ROW_MAIN]:
        if eff.summon_origin_requirement not in (SummonOrigin.ANY, None):
            base -= 1.0

    # ===== 事件触发型COND扣分（P17修复） =====
    # spec items 10-12: 自己对同调/融合/超量/链接/仪式/灵摆召唤成功时
    #                   对方把怪兽特殊召唤成功时
    _COND_EVENT_P_MAP = {
        TriggerCondition.ON_SYNCHRO_SUMMON: 0.40,
        TriggerCondition.ON_FUSION_SUMMON: 0.35,
        TriggerCondition.ON_XYZ_SUMMON: 0.45,
        TriggerCondition.ON_LINK_SUMMON: 0.55,
        TriggerCondition.ON_RITUAL_SUMMON: 0.25,
        TriggerCondition.ON_PENDULUM_SUMMON: 0.30,
    }
    _EVENT_TRIGGER_CONDITIONS = set(_COND_EVENT_P_MAP.keys())
    for eff in card.ceffects[ROW_MAIN]:
        if get_trigger_condition(eff) in _EVENT_TRIGGER_CONDITIONS:
            p_event = _COND_EVENT_P_MAP.get(get_trigger_condition(eff), 0.50)
            # 扣分 = -(1.5 + (1-P)*3) → 正向penalty = 1.5 + (1-P)*3
            cond_penalty = 1.5 + (1.0 - p_event) * 3.0
            base -= cond_penalty
        # 对方把怪兽特殊召唤成功时 → -2.0 + P(对手特召)
        if (get_trigger_condition(eff) == TriggerCondition.ON_SPECIAL_SUMMON
                and getattr(eff, 'trigger_subject', None) is not None
                and 'OPPONENT' in str(get_trigger_decl(eff).trigger_subject)):
            p_opponent_ss = 0.7  # 默认
            cond_penalty = 2.0 - p_opponent_ss
            base -= cond_penalty

    # P52-FIX-7: cost隐式前置条件检测
    condition_discount = detect_cost_precondition(card, deck)
    if condition_discount < 1.0:
        base *= condition_discount

    # §4.1.3: COND隐式条件扣分 (spec line 9010)
    zone_info = _detect_implicit_zone_condition(card)
    if zone_info[0] is not None:
        zone_name, has_all = zone_info
        P = ZONE_OCCUPANCY_PROBS.get(zone_name, 0.5)
        cond_penalty = 1.5 - P * 1.5
        if has_all:
            cond_penalty *= 1.2
        base -= cond_penalty

    # §4.3 COND扣分表
    base -= _calculate_cond_table_penalty(card, deck)

    # P44-GAP-5: 跨卡前提依赖检测（cross_card_prerequisite_check）
    total_prereq_penalty, prereqs = detect_cross_card_prerequisites(card, deck)
    for pr in prereqs:
        if pr.get('is_satisfiable', True) is False:
            base += pr.get('acc_penalty', 0.0)  # acc_penalty 为负值，+= 实现扣分
        else:
            # 可满足的前提：按概率折扣
            p_sent_to_gy = pr.get('p_sent_to_gy', 1.0)
            penalty = pr.get('acc_penalty', 0.0) * (1.0 - p_sent_to_gy)  # 负值×(1-p)→仍为负
            base += penalty

    # 自肃扣分（排除OPPONENT_ONLY正面封锁）
    for eff in card.ceffects[ROW_MAIN]:
        for lock in eff.self_lock:
            if lock.scope == 'OPPONENT_ONLY':
                continue
            base -= 0.5

    # P54-FIX-1: self_lock_opportunity_cost
    base -= _calculate_lock_opportunity_cost(card, deck)

    # acc.md §4.3: USE_RESTRICTION 素材使用限制惩罚（从 ICP 迁入，框架定义在 ACC COND）
    base += _use_restriction_penalty(card, deck)

    # P23-G6: COND修正 —— 若 C 的出场/发动依赖卡 B，且 B 可出性高 → COND 扣分减轻
    # 遍历 C 的 reference_graph 边，edge_type == "TI" 表示 C 依赖目标卡
    ref_edges = getattr(card, 'reference_graph_edges', None) or []
    if ref_edges:
        for edge in ref_edges:
            if isinstance(edge, (list, tuple)) and len(edge) >= 2:
                target_name = edge[0]
                edge_type = edge[1] if len(edge) >= 3 else "TO"
                if edge_type != "TI":
                    continue
                target_card = next(
                    (X for X in deck if X.cname == target_name),
                    None
                )
                if target_card is not None:
                    target_isd = _calculate_isd(target_card, deck)
                    if target_isd >= 7.0:
                        # B 容易出场 → C 的触发条件更易满足
                        card.COND_penalty_relief += 0.5  # 减轻 COND 扣分
                        base = min(10.0, base + 0.5)

    return clamp(base, 0, 10)
from ._lock_self import _calculate_lock_opportunity_cost
from ._search_chain import check_search_chain_feasibility
from probability_tables import ZONE_OCCUPANCY_PROBS
from ._use_restriction import _use_restriction_penalty
