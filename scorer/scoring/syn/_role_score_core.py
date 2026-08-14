"""_role_score_core — 由 syn.py 拆出(含 3 巨函数手术产物)"""

from typing import Dict, List, Optional, Set, Tuple

from model.card import (
    Card, Effect, TriggerCondition, AtomEffect,
    CostAtom, CostEvent, ScopeCondition, TriggerConstraint,
    TargetType, TimingWord,
)


from ._roles_core import classify_roles_full
from ._role_counts import _count_cards_with_role
from ._role_quality import _assess_generic_role_quality
from ._role_score_r9 import _score_r9_r12, _score_r13_r16
from ._role_score_extra import _score_generic_material_fodder, _score_sacrifice_outlet, _apply_flat_other_roles
from ._role_score_bonus import _calc_soft_endboard_bonus, _calc_passive_lock_bonus, _calc_event_summon_bonus, _calc_endboard_coverage
from ._role_score_fusion import _score_fusion_payout, _score_link_climber
from ._role_score_tribute import _score_tribute_fodder

def _calc_role_score(card, deck):
    roles = classify_roles_full(card, deck)
    base = 0.0
    # D1=C（2026-08-14）：role 补位（_score_core_roles）是卡组级评价，不进逐卡 SYN。
    # 保留 _score_core_roles 计算供诊断（deck 级 role_distribution），不在此乘入 role_score。
    base, bs_component = _score_r9_r12(card, deck, roles, base)
    base = _score_r13_r16(card, deck, roles, base)
    base = _score_generic_material_fodder(card, deck, roles, base)
    base = _score_sacrifice_outlet(card, deck, roles, base)
    base = _apply_flat_other_roles(roles, base)
    base = _calc_soft_endboard_bonus(card, roles, base)
    base = _calc_passive_lock_bonus(card, base)
    base = _calc_event_summon_bonus(card, deck, base)
    base = _calc_endboard_coverage(card, deck, roles, base)
    # --- R11 Beatstick: 若同时匹配 R9 (Buffer) 且 ATK ≥ 3000 → +0.5 ---
    if "Beatstick" in roles and "Buffer" in roles and card.catk and card.catk >= 3000:
        base += 0.5
    base = _score_fusion_payout(card, deck, roles, base, bs_component)
    base = _score_link_climber(card, deck, roles, base)
    base = _score_tribute_fodder(card, deck, roles, base)
    return base


def _covers_other_monsters(atom: AtomEffect) -> bool:
    """其他怪兽判定（spec §5.5 R4）"""
    if atom.protection_target in ("SCOPE_OTHERS", "SCOPE_ALL"):
        return True
    # fallback: 直接检查 scope 条件
    if atom.scopes_groups:
        for sg in atom.scopes_groups:
            for s in sg:
                st = s.scope_type if hasattr(s, 'scope_type') else ''
                if st in ("ARCHETYPE", "RACE", "MONSTER_CARD_TYPE", "MONSTER_CARD_TYPE_SINGLE",
                          "ATTRIBUTE", "LEVEL_RANGE", "ATK_RANGE", "ANY_MONSTER", "ANY_CARD"):
                    return True
                if st != "SELF_ONLY":
                    return True
    return False


def _score_core_roles(card, deck, roles, base):
    roles = classify_roles_full(card, deck)
    
    core_roles = ["Starter", "Extender", "Searcher", "EndBoard", "Handtrap", "Recovery", "BoardBreaker"]
    base = 0.0
    
    # === R1~R8 角色匹配：count-based scoring with overflow quality floor ===
    for role in core_roles:
        if role in roles:
            role_count_in_D = _count_cards_with_role(deck, role, exclude_name=card.cname)
            if role_count_in_D == 0:
                base += 3.0   # 填补空白
            elif role_count_in_D <= 2:
                base += 1.5   # 增强薄弱环节
            elif role_count_in_D <= 5:
                base += 0.5   # 常规补充
            else:
                # P20修复：溢出时不再返回0，而是质量保底 + 质量加成
                quality_scores_D = []
                for X in deck:
                    if X.cname == card.cname:
                        continue
                    X_roles = classify_roles_full(X, deck)
                    if role in X_roles:
                        quality_scores_D.append(_assess_generic_role_quality(X, role))
                quality_scores_D.sort()
                median_quality = quality_scores_D[len(quality_scores_D) // 2] if quality_scores_D else 0.0
                C_quality = _assess_generic_role_quality(card, role)
                quality_bonus = max(0.0, C_quality - median_quality) * 0.5
                base += max(0.15, quality_bonus)  # 最少15%保底
    return base
