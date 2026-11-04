from model.card import get_trigger_condition

"""_role_score_fusion — 由 syn.py 拆出(含 3 巨函数手术产物)"""

from typing import Dict, List, Optional, Set, Tuple

from model.card import (
    Card, TriggerCondition, AtomEffect, ROW_MAIN,
    CostAtom, CostEvent, ScopeCondition, TriggerConstraint,
    TargetType, TimingWord, material_requirement, iter_effect_groups, iter_effect_groups_full,

)


from ._constants import _CORE_ROLES, _OTHER_ROLE_SCORES
from ._role_counts import _count_cards_with_role
from ._role_quality import _has_self_constraint_trigger
from ._deck_strategy import classify_deck_strategy

def _score_fusion_payout(card, deck, roles, base, bs_component):
    # --- R17 FusionPayout: 按产出类型数分级 ---
    # spec：具体值由产出原子总数决定：2类→2.0, 3类→2.5, 4类以上→3.0（替换基础2.0）
    fp_component = 0.0
    fp_contribution = 0.0
    if "FusionPayout" in roles:
        # 先移除R9+阶段已加的flat值（2.0），后续以精确计算替换
        base -= _OTHER_ROLE_SCORES.get("FusionPayout", 2.0)
        payout_type_count = 0
        for _, full, atoms in iter_effect_groups_full(card, ROW_MAIN):
            if get_trigger_condition(full) == TriggerCondition.ON_FUSION_SUMMON:
                payout_types = set()
                for a in atoms:
                    at = a.type or ""
                    if at.startswith("LP_DAMAGE"): payout_types.add("burn")
                    if at in ("DESTROY", "BANISH", "BOUNCE", "SEND_TO_GY"): payout_types.add("removal")
                    if at.startswith("SEARCH") or at.startswith("DRAW"): payout_types.add("search")
                    if at.startswith("SS_"): payout_types.add("summon")
                    if at.startswith("RECOVER"): payout_types.add("recover")
                payout_type_count = len(payout_types)
                break
        fp_component = 2.0
        if payout_type_count == 2:
            fp_component = 2.0
        elif payout_type_count == 3:
            fp_component = 2.5
        elif payout_type_count >= 4:
            fp_component = 3.0

        # --- FusionPayout自身约束折扣 ---
        # spec: 若融合召唤的触发是"自身约束"（文本含"这张卡融合召唤成功时"）→ role_score ×0.85
        # 仅作用于FusionPayout组件，不影响其他角色贡献
        if _has_self_constraint_trigger(card, TriggerCondition.ON_FUSION_SUMMON):
            fp_component *= 0.85
        
        # --- FusionPayout count-based scoring（ISSUE-8修复·新增）---
        fp_role_count = _count_cards_with_role(deck, "FusionPayout", exclude_name=card.cname)
        if fp_role_count == 0:
            fp_contribution = fp_component
        elif fp_role_count <= 2:
            fp_contribution = fp_component * 0.6
        elif fp_role_count <= 4:
            fp_contribution = fp_component * 0.3
        else:
            fp_contribution = 0.10 * fp_component  # P20修复：溢出时最低10%保底
        base += fp_contribution

    # --- FusionPayout与Beatstick非叠加规则（取最高role_score，避免重复计分）---
    # spec §5.5 R17: 若同时满足FusionPayout和Beatstick → 取两者最高role_score（非叠加）
    if "FusionPayout" in roles and "Beatstick" in roles:
        if bs_component > fp_contribution:
            base -= fp_contribution  # keep Beatstick, remove FusionPayout
        else:
            base -= bs_component  # keep FusionPayout, remove Beatstick
    return base


def _score_link_climber(card, deck, roles, base):
    # ===== R18: LinkClimber 链接攀爬中转件 =====
    # spec §5.5 R18: 具体值由素材阀值决定：C.link_rating == 1 → +2.5, == 2 → +2.0, == 3 → +1.5
    if "LinkClimber" in roles:
        # 先移除R9+阶段已加的flat值（2.0），后续以精确计算替换
        base -= _OTHER_ROLE_SCORES.get("LinkClimber", 2.0)
        lr = card.clink or 2
        lc_component = 2.0
        if lr == 1:
            lc_component = 2.5
        elif lr == 3:
            lc_component = 1.5
        
        # --- LinkClimber自身约束折扣 ---
        # spec: 若触发条件为"自身约束"（文本含"这张卡连接召唤成功时"）→ role_score ×0.85
        if _has_self_constraint_trigger(card, TriggerCondition.ON_LINK_SUMMON):
            lc_component *= 0.85
        
        # --- LinkClimber泛用素材溢价 ---
        # spec: 若素材要求宽松（任意怪兽×N，specificity ≥ 0.7）→ role_score ×1.1
        material_req = material_requirement(card)
        if material_req is not None:
            try:
                spec = card.material_specificity
                if spec >= 0.7:
                    lc_component *= 1.1
            except Exception:
                pass
        
        # --- LinkClimber vs BoardBreaker 非叠加规则 ---
        # spec: 若同时满足LinkClimber和BoardBreaker → 取两者最高role_score
        if "BoardBreaker" in roles:
            bb_contribution = 0.0
            if "BoardBreaker" in _CORE_ROLES:
                bb_count = _count_cards_with_role(deck, "BoardBreaker", exclude_name=card.cname)
                if bb_count == 0:
                    bb_contribution = 3.0
                elif bb_count <= 2:
                    bb_contribution = 1.5
                elif bb_count <= 5:
                    bb_contribution = 0.5
                else:
                    bb_contribution = 0.15
            else:
                bb_contribution = _OTHER_ROLE_SCORES.get("BoardBreaker", 1.5)
            if bb_contribution > lc_component:
                lc_component = 0.0  # keep BoardBreaker, remove LinkClimber
            else:
                base -= bb_contribution  # keep LinkClimber, remove BoardBreaker
        
        # ===== LinkClimber 策略权重修饰（spec §5.5 R18策略权重表）=====
        # 仅作用于 LinkClimber 自身的贡献部分，不影响其他角色
        strategy = classify_deck_strategy(deck)
        strategy_multipliers = {
            "COMBO": 1.5,
            "CONTROL": 0.8,
            "AGGRO": 1.0,
            "BURN": 0.7,
            "MILL_STRATEGY": 1.0,
            "MIDRANGE": 1.2,
        }
        multiplier = strategy_multipliers.get(strategy, 1.0)
        lc_component *= multiplier
        
        # --- LinkClimber count-based scoring ---
        lc_role_count = _count_cards_with_role(deck, "LinkClimber", exclude_name=card.cname)
        if lc_role_count == 0:
            base += lc_component
        elif lc_role_count <= 2:
            base += lc_component * 0.6
        elif lc_role_count <= 4:
            base += lc_component * 0.3
        else:
            base += 0.10 * lc_component  # P20修复：溢出时最低10%保底
    return base
