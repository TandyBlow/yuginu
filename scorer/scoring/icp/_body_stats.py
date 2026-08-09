"""_body_stats — 由 icp.py 拆出(含 calculate_effect_icp 手术产物)"""

import re
from typing import List, Optional

from model.card import (
    Card, AtomEffect, Rider,
    has_declaration,
)
from database.card_db import TYPE_RITUAL, TYPE_FUSION, TYPE_SYNCHRO, TYPE_XYZ, TYPE_LINK
from probability_tables import (
    ATK_NORM, DEF_NORM, LEVEL_NORMALIZATION, STAT_EXPECT,
)
from utils import clamp, lookup_norm


from ._scope_match import _scope_condition_matches_card

def adjust_ignore_summon_cond_bonus(atom: AtomEffect, current_base: float, deck: Optional[List[Card]] = None) -> float:
    """P41-8: RIDER_IGNORE_SUMMON_COND 冗余检测。

    当"无视召唤条件"修饰器的目标怪兽本身并无召唤条件限制时，
    ×1.5 加成应降级。使用 scope 条件和 D（卡组数据）检测实际受限比例。

    流程:
        1. 若 deck 可用，通过 resolve_scope_to_cards 获取目标卡列表，
           检查每张是否有召唤条件限制（额外卡组怪兽类型/cannot_be_special_summoned 等）
        2. 若 deck 不可用，回退到 scope 条件启发式判断：
           MONSTER_CARD_TYPE_SINGLE 涉及额外卡组类型→高受限；
           ARCHETYPE→中等受限（保守保留加成）；否则→低受限
        3. 根据受限比例调整加成
    """
    # 仅对 RIDER_IGNORE_SUMMON_COND 生效
    if atom.rider != Rider.RIDER_IGNORE_SUMMON_COND:
        return current_base

    # 判断 scopes_groups 是否包含任何有效 scope 条件
    def _has_any_scope_conditions(scopes_groups) -> bool:
        for scopes in scopes_groups:
            for scope in scopes:
                st = scope.scope_type if hasattr(scope, 'scope_type') else ''
                if st:
                    return True
        return False

    has_scope = atom.scopes_groups and _has_any_scope_conditions(atom.scopes_groups)

    # ——— 分支1: deck 可用且存在有效 scope，执行完整卡级检测 ———
    if has_scope and deck is not None and len(deck) > 0:
        num_with_restriction = 0
        total_checked = 0
        for scopes in atom.scopes_groups:
            for card_in_deck in deck:
                # 检查 card_in_deck 是否匹配所有 scope 条件
                matches = True
                for scope in scopes:
                    st = scope.scope_type if hasattr(scope, 'scope_type') else ''
                    if not st:
                        continue
                    if not _scope_condition_matches_card(card_in_deck, scope):
                        matches = False
                        break
                if not matches:
                    continue
                total_checked += 1
                # 检查是否有召唤条件限制
                has_restriction = (
                    card_in_deck.card_type & (TYPE_RITUAL | TYPE_FUSION |
                                             TYPE_SYNCHRO | TYPE_XYZ | TYPE_LINK)
                    or has_declaration(card_in_deck, "CANNOT_SPECIAL_SUMMON")
                    or has_declaration(card_in_deck, "CANNOT_NORMAL_SUMMON")
                    or '才能从额外卡组特殊召唤' in card_in_deck.effect_text
                    or bool(re.search(r'必须用.{0,10}才能特殊召唤', card_in_deck.effect_text))
                )
                if has_restriction:
                    num_with_restriction += 1

        if total_checked == 0:
            return current_base * 1.5  # 无匹配卡→保守保留

        ratio_restricted = num_with_restriction / total_checked
        if ratio_restricted >= 0.8:
            return current_base * 1.5       # 保留 ×1.5
        elif ratio_restricted >= 0.5:
            return current_base * 1.35  # 等效 ×1.35
        elif ratio_restricted >= 0.2:
            return current_base * 1.15  # 等效 ×1.15
        else:
            return current_base * 1.05  # 等效 ×1.05

    # ——— 分支2: deck 不可用或无有效 scope → scope 启发式判断 ———
    if not has_scope:
        # 无有效 scope → 无法判断，保守保留全加成
        return current_base * 1.5

    has_extra_deck_type_scope = False
    has_archetype_scope = False
    for scopes in atom.scopes_groups:
        for scope in scopes:
            st = scope.scope_type if hasattr(scope, 'scope_type') else ''
            sv = scope.value if hasattr(scope, 'value') else ''
            if st == 'MONSTER_CARD_TYPE_SINGLE' and sv in ('RITUAL', 'FUSION', 'SYNCHRO', 'XYZ', 'LINK'):
                has_extra_deck_type_scope = True
            if st == 'ARCHETYPE':
                has_archetype_scope = True

    if has_extra_deck_type_scope:
        # 明确指定了额外卡组怪兽类型→必然受限→保留 ×1.5
        return current_base * 1.5
    elif has_archetype_scope:
        # 有字段限制→推测中等受限→保守保留 ×1.5
        return current_base * 1.5
    else:
        # 泛用 scope（如 4星以下怪兽）→推测低受限→等效 ×1.15
        return current_base * 1.15


def dynamic_body_baseline(card: Card) -> float:
    """动态身板基线（§3.4.4 P38新增·I1修复）
    反映卡在场上作为一个怪兽身体的基础存在价值。
    基于等级分档，而非旧硬编码5。
    """
    level = card.level or 0
    if level <= 4:
        return 2.5
    elif level <= 6:
        return 1.5
    elif level <= 8:
        return 1.0
    else:  # level >= 9
        return 0.5


def normal_monster_icp_path(card: Card) -> float:
    """通常怪兽替代ICP计算路径（§3.4.4 P37新增·通常怪兽覆盖修复）
    不依赖效果文本提取，从ATK/DEF/Level/Race/Attribute通过统计基线模型机械计算。
    """
    baseline = dynamic_body_baseline(card)
    battle_stat = _calculate_battle_stat_icp(card)
    raw = baseline + battle_stat
    return round(clamp(raw, 0, 10), 1)


def _calculate_battle_stat_icp(card: Card) -> float:
    """战斗身板ICP贡献（§3.2.1 X）——P53-ARCH-7/ARCH-8/P53-FIX-6"""
    # P53-ARCH-7: stat_resolution_path——"?" ATK/DEF的状态解析
    if card.stat_resolution_path is not None:
        sr = card.stat_resolution_path
        atk_val = lookup_norm(ATK_NORM, sr.resolved_atk or 0)
        def_val = lookup_norm(DEF_NORM, sr.resolved_def or 0)
        # P53-FIX-6: resolution_probability折扣
        # 区别于"天生ATK=N"的卡，条件性ATK需乘以resolution_probability
        atk_val *= sr.resolution_probability
        def_val *= sr.resolution_probability
    elif card.atk is not None:
        atk_val = lookup_norm(ATK_NORM, card.atk)
        def_val = lookup_norm(DEF_NORM, card.def_value)
    else:
        # ATK=None（"?"且无stat_resolution）——使用保守估值
        atk_val = 1.0  # 中等ATK的默认估值
        def_val = 0.5
    
    level_val = LEVEL_NORMALIZATION.get(card.level or 0, 0.3)
    stat_base = atk_val + def_val + level_val
    
    # P53-ARCH-8: 超高ATK/DEF在OBB/VUL中的溢价（已通过ATK_NORM非线性扩展体现）
    # 质量修正
    quality = 1.0
    if card.level and card.level in STAT_EXPECT:
        exp_atk, exp_def = STAT_EXPECT[card.level]
        atk = card.atk or 1500
        # 若使用stat_resolution，优先用解析值
        if card.stat_resolution_path and card.stat_resolution_path.resolved_atk is not None:
            atk = card.stat_resolution_path.resolved_atk
        defv = card.def_value or 1500
        atk_dev = (atk - exp_atk) / max(exp_atk, 1)
        def_dev = (defv - exp_def) / max(exp_def, 1)
        composite_dev = 0.65 * atk_dev + 0.35 * def_dev
        quality = clamp(1.0 + composite_dev * 0.5, 0.6, 1.4)
    
    # P53-FIX-3: 身板替代范式——当同一Effect含ATK_BECOME+DEF_BECOME两者同步设置时
    # stat_replacement_value已在calculate_effect_icp中处理，此处不再额外加分
    from ._shared_opt import _detect_stat_replacement  # lazy: 避 _body_stats↔_shared_opt 环
    has_stat_replacement = _detect_stat_replacement(card)
    if has_stat_replacement:
        # 身板价值已通过ATK_BECOME+DEF_BECOME的替代范式计入→不重复计算原始身板
        return 0.0
    
    return stat_base * quality * 1.35  # timing: 1.0 × 1.35(主动修正)
