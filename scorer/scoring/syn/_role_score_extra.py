"""_role_score_extra — 由 syn.py 拆出(含 3 巨函数手术产物)"""

import re
from typing import Dict, List, Optional, Set, Tuple

from model.card import (
    Card, Effect, TriggerCondition, AtomEffect,
    CostAtom, CostEvent, ScopeCondition, TriggerConstraint,
    TargetType, TimingWord, material_requirement,
)
from database.card_db import TYPE_NORMAL


from ._constants import _CORE_ROLES, _OTHER_ROLE_SCORES
from ._role_counts import _count_cards_with_role
from ._deck_strategy import classify_deck_strategy
from ._synergy_asymmetry import count_cards_in_D_needing_combo
from ._cost_ti_score import calculate_cost_ti_score

def _score_generic_material_fodder(card, deck, roles, base):
    # === R20: GenericMaterialFodder（泛用素材件·P37新增·通常怪兽覆盖修复）===
    # §5.5 R20: 核心价值在于无特殊效果但等级/种族/属性适合作为D中其他怪兽的素材
    if "GenericMaterialFodder" in roles:
        material_adaptability = 0.0
        for M in deck:
            if M.cname == card.cname:
                continue
            mr = material_requirement(M)
            if mr is None:
                continue
            # 精确指名材料：如果M指名了唯一特定卡且不是C，则跳过
            if mr.named_material and mr.named_material != card.cname:
                continue
            # 按spec顺序检查约束类型（RACE→ATTRIBUTE→LEVEL→ARCHETYPE→宽松素材）
            if mr.race_restriction and card.crace and mr.race_restriction in card.crace:
                material_adaptability += 0.3
            elif mr.attribute_restriction and card.cattr and mr.attribute_restriction in card.cattr:
                material_adaptability += 0.3
            elif ((mr.level_min is not None or mr.level_max is not None or mr.rank is not None)
                  and card.clevel is not None):
                level_ok = True
                if mr.level_min is not None and card.clevel < mr.level_min:
                    level_ok = False
                if mr.level_max is not None and card.clevel > mr.level_max:
                    level_ok = False
                if mr.rank is not None and card.clevel != mr.rank:
                    level_ok = False
                if level_ok:
                    material_adaptability += 0.3
            elif mr.archetype_restriction and card.carchetypes and mr.archetype_restriction in card.carchetypes:
                material_adaptability += 0.5
            elif mr.material_specificity >= 0.5:
                material_adaptability += 0.2
        base_bonus = min(2.0, material_adaptability * 1.5)

        # === P38增强·G3/G4：通常怪兽专用支援卡的分层协同价值 ===
        if card.ctype & TYPE_NORMAL:
            normal_fodder_bonus = 0.0
            for X in deck:
                if X.cname == card.cname:
                    continue
                eff_text = X.cdesc or ""
                if "通常怪兽" not in eff_text:
                    continue
                # 按上下文分类（spec P38: 丢弃通常怪兽抽2→0.8, 加攻/仅对象→0.5, 检索/特召→0.6, 素材收益→0.4）
                if re.search(r'(丢弃|破坏).{0,20}通常怪兽.{0,20}(抽|draw)', eff_text, re.I):
                    normal_fodder_bonus += 0.8
                elif re.search(r'(仅以通常怪兽为对象|只能选择通常怪兽|通常怪兽才能攻击)', eff_text):
                    normal_fodder_bonus += 0.5
                elif re.search(r'(检索|加入手卡|特殊召唤|特召).{0,20}通常怪兽', eff_text, re.I):
                    normal_fodder_bonus += 0.6
                elif re.search(r'通常怪兽.{0,20}(素材|祭品|解放).{0,20}(场合|时|可以)', eff_text):
                    normal_fodder_bonus += 0.4
                else:
                    normal_fodder_bonus += 0.2  # 低价值：泛用提及"通常怪兽"
            normal_fodder_bonus = min(2.0, normal_fodder_bonus)

            # === P38新增·G4：通常怪兽作为"不可替代专用目标"的额外溢价 ===
            dedicated_target_bonus = 0.0
            for X in deck:
                if X.cname == card.cname:
                    continue
                eff_text = X.cdesc or ""
                if re.search(r'(以通常怪兽为对象|选通常怪兽|选择通常怪兽)', eff_text):
                    dedicated_target_bonus += 0.7
            dedicated_target_bonus = min(1.5, dedicated_target_bonus)
            base_bonus += normal_fodder_bonus + dedicated_target_bonus

        # count-based scoring（spec §5.5 R20: 数量竞争→边际价值递减）
        role_count_in_D = _count_cards_with_role(deck, "GenericMaterialFodder", exclude_name=card.cname)
        if role_count_in_D == 0:
            base += base_bonus
        elif role_count_in_D <= 3:
            base += base_bonus * 0.6
        elif role_count_in_D <= 6:
            base += base_bonus * 0.3
        else:
            base += 0.10 * base_bonus
    return base


def _score_sacrifice_outlet(card, deck, roles, base):
    # === R21: SacrificeOutlet（牺牲引擎件·P52-FIX-6）===
    # 角色价值 = 传导效率（chain_efficiency基于cost事件→TI触发）
    if "SacrificeOutlet" in roles:
        chain_efficiency = calculate_cost_ti_score(card, deck)
        # P41-10: SacrificeOutlet策略权重修饰（spec策略权重表SacrificeOutlet列）
        so_strategy = classify_deck_strategy(deck)
        so_strategy_multipliers = {
            "COMBO": 1.8,
            "CONTROL": 1.5,
            "AGGRO": 0.8,
            "BURN": 2.0,
            "MILL_STRATEGY": 1.4,
            "MIDRANGE": 1.4,
        }
        chain_efficiency *= so_strategy_multipliers.get(so_strategy, 1.0)
        role_count_in_D = _count_cards_with_role(deck, "SacrificeOutlet", exclude_name=card.cname)
        if role_count_in_D == 0:
            base += chain_efficiency * 1.0  # 唯一引擎件
        elif role_count_in_D <= 3:
            base += chain_efficiency * 0.6
        else:
            base += chain_efficiency * 0.3  # 引擎件过多→边际价值递减
    return base


def _apply_flat_other_roles(roles, base):
    # === 其余角色（R17+ 及非spec角色）：flat sum ===
    for role in roles:
        if role not in _CORE_ROLES and role not in ("Buffer", "Utility", "Beatstick", "GrudgeFloater", "ScaleProvider", "TunerProvider", "MillTrigger", "Garnet", "BattlePositionChanger", "GenericMaterialFodder", "SacrificeOutlet"):
            base += _OTHER_ROLE_SCORES.get(role, 0.0)
    return base
