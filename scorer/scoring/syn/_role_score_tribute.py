from model.card import get_trigger_condition

"""_role_score_tribute — 由 syn.py 拆出(含 3 巨函数手术产物)"""

from database.card_db import TYPE_MONSTER
from typing import Dict, List, Optional, Set, Tuple

from model.card import (
    Card, TriggerCondition, AtomEffect, ROW_MAIN,
    CostAtom, CostEvent, ScopeCondition, TriggerConstraint,
    TargetType, TimingWord, all_atoms, iter_effect_groups_full,

)


from ._constants import _OTHER_ROLE_SCORES
from ._role_counts import _count_cards_with_role

def _score_tribute_fodder(card, deck, roles, base):
    # ===== R19: TributeFodder（祭品提供件）角色匹配（ISSUE-8修复·新增）=====
    if "TributeFodder" in roles:
        # 先移除R9+阶段已加的flat值（1.2），后续以精确计算替换
        base -= _OTHER_ROLE_SCORES.get("TributeFodder", 1.2)

        # 提取TRIBUTE_SUBSTITUTE_DOUBLE原子的倍率（默认2）
        tf_all_atoms = list(all_atoms(card, ROW_MAIN))
        tribute_count = 2
        for a in tf_all_atoms:
            if a.type == "TRIBUTE_SUBSTITUTE_DOUBLE":
                try:
                    tribute_count = int(a.quantity) if a.quantity else 2
                except (ValueError, TypeError):
                    tribute_count = 2
                break

        # 基础加成（由"可作为N只解放"决定）
        if tribute_count >= 3:
            base_bonus = 2.0
        else:
            base_bonus = 1.5

        # 自身特召可用性：若该卡可从手卡自跳（SS_SELF_FROM_HAND）→ 无需消耗通召即可成为祭品
        has_self_ss_fodder = any(
            a.type in ("SS_SELF_FROM_HAND", "SS_SELF_FROM_GY", "IGNITION_FROM_HAND")
            for a in tf_all_atoms
        ) or any(
            get_trigger_condition(full) == TriggerCondition.IGNITION_FROM_HAND
            for _, full, _ in iter_effect_groups_full(card, ROW_MAIN)
        )
        if has_self_ss_fodder:
            base_bonus *= 1.5  # 自跳后立即充当祭品，战略价值倍增

        # D中上级怪兽密度：无"被服务对象"则此角色价值缩水
        lv5plus_count = sum(1 for c in deck if c.ctype & TYPE_MONSTER and c.clevel is not None and c.clevel >= 5)
        if lv5plus_count < 2:
            base_bonus *= 0.3  # 几乎无人利用此属性
        elif lv5plus_count < 4:
            base_bonus *= 0.7

        # Count-based scoring
        tf_role_count = _count_cards_with_role(deck, "TributeFodder", exclude_name=card.cname)
        if tf_role_count == 0:
            base += base_bonus
        elif tf_role_count <= 2:
            base += base_bonus * 0.6
        elif tf_role_count <= 4:
            base += base_bonus * 0.3
        else:
            base += 0.10 * base_bonus  # P20修复：溢出时最低10%保底
    return base
