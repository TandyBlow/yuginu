from model.card import get_trigger_condition

"""_isd_srs — 由 acc.py 拆出"""


from typing import Dict, List, Optional, Set, Tuple

from model.card import Card, TriggerCondition, SummonOrigin, TriggerSubject, AmplificationConditionType, StapleCard, Lock, has_declaration, ROW_MAIN, iter_effect_groups_full
from database.card_db import TYPE_FUSION, TYPE_SYNCHRO, TYPE_XYZ, TYPE_LINK
from utils import clamp
import re

# 2026-08-11 修 NameError：SUMMON_RULE Type1/Type2 拆分后此路径挂接 Type 2（INHERENT_SUMMON），
# 依赖的 cost/素材可达性函数从 scoring.isd_extensions 导入（与 _isd_calc 同源）。
from scoring.isd_extensions import (
    summon_rule_cost_feasibility, summon_rule_cost_ease,
    tribute_accessibility_by_atk_def, named_card_requirement_isd_penalty,
)

def _isd_summon_rule_self(card: Card, deck: List[Card]) -> float:
    """SUMMON_RULE/INHERENT_SUMMON 自身规则特召ISD (spec §4.1.1 P53-ARCH-9)"""
    # 主卡组怪兽
    level = card.clevel or 4

    # P53-ARCH-9: SUMMON_RULE_SELF ISD路径
    # 适用于"不能通常召唤。满足条件X才能特殊召唤"且非额外卡组怪兽
    # 使用SummonOrigin.SPECIAL_SUMMONED_BY_OWN_RULE标记
    # 2026-08-13 迁移：Type 1 SUMMON_RULE 迁为 CANNOT_SPECIAL_SUMMON_EXCEPT_OWN_METHOD
    # 声明原子（ceffects[0]）；Type 2 INHERENT_SUMMON 保留 row1 读取。
    is_summon_rule_self = (
        has_declaration(card, "CANNOT_SPECIAL_SUMMON_EXCEPT_OWN_METHOD")
        or any(
            get_trigger_condition(full) == TriggerCondition.INHERENT_SUMMON
            for _, full, _ in iter_effect_groups_full(card, ROW_MAIN)
        )
    )
    # spec: 三条伴必须同时满足
    #   (1) cannot_be_normal_summoned == True
    #   (2) monster_type 非额外卡组类型
    #   (3) 效果文本含 SUMMON_RULE / INHERENT_SUMMON
    if is_summon_rule_self and has_declaration(card, "CANNOT_NORMAL_SUMMON") and not (card.ctype & (TYPE_FUSION | TYPE_SYNCHRO | TYPE_XYZ | TYPE_LINK)):
        # P53-ARCH-9: SUMMON_RULE自身规则特召ISD (spec §4.1.1 line 8292-8301)
        # ISD_summon_rule_self = clamp(
        #     3.0 + summon_rule_cost_feasibility × 4.0 + tribute_accessibility × 3.0,
        #     1.0, 10.0
        # )
        cost_feasibility = summon_rule_cost_feasibility(card, deck)
        # SUMMON_RULE场景使用ATK+DEF分布的tribute_accessibility
        ta = tribute_accessibility_by_atk_def(card, deck)
        base = clamp(3.0 + cost_feasibility * 4.0 + ta * 3.0, 1.0, 10.0)
        # P53-FIX-4: summon_rule_cost_ease修正
        ease = summon_rule_cost_ease(card, deck)
        effective_feasibility = cost_feasibility * (1.0 + ease * 0.3)
        base = clamp(3.0 + effective_feasibility * 4.0 + ta * 3.0, 1.0, 10.0)
        # P50-FIX-10: named_card_requirement_ISD_penalty——SUMMON_RULE中指定卡名费用（加性惩罚）
        # spec §4.1.1: 若出场条件涉及从卡组除外/送墓/解放特定卡名且D中缺乏目标卡，ISD额外折扣
        base += named_card_requirement_isd_penalty(card, deck)
        base = max(base, 1.0)  # 保底不归零（但惩罚可使ISD降到1.0）
        return base
from probability_tables import ZONE_OCCUPANCY_PROBS
