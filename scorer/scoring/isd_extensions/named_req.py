from model.card import effect_heads
from model.card import get_trigger_condition

"""isd_extensions.named_req — 由 split_isd_extensions.py 从 isd_extensions.py 逐字切出。"""

from utils import clamp

from model.card import Card, TriggerCondition, AtomEffect, TargetOwner, declaration_names, ROW_MAIN, iter_effect_groups_full, meta_value
import re

def named_card_requirement_isd_penalty(card: Card, deck: list[Card]) -> float:
    """P50-FIX-10: SUMMON_RULE指定卡名费用对ISD的惩罚

    当SUMMON_RULE的出场条件涉及将特定卡名的卡除外/送墓/解放时
    （如"从手卡·卡组把1只「究极宝玉神 虹龙」除外"），
    ISD受限于D中是否存在目标卡。此约束是卡组建设层面的硬约束
    ——若D中不投入目标卡，C完全无法出场。

    返回值 ∈ [-10.0, 0.0]，负值表示对ISD的惩罚（加性修正）。
    非SUMMON_RULE或无指名卡依赖时返回0.0。

    spec §4.1.1 (P50-FIX-10):
    - target_count == 0 → -10.0 (ISD归零)
    - target_count == 1 → -2.0 (+回收减免)
    - target_count == 2 → -0.5
    - target_count >= 3 →  0.0
    """
    # 仅对 INHERENT_SUMMON（Type 2，含玩家动作/cost 的固有自召）生效。
    # 2026-08-13 迁移：Type 1 SUMMON_RULE 纯限制无 cost，迁为声明原子后不在 row1，
    # 其无指名卡费用，此惩罚不适用（指定卡名依赖已由 NAME_REFERENCE 声明原子承担）。
    has_summon_rule = any(
        get_trigger_condition(m) == TriggerCondition.INHERENT_SUMMON
        for m in effect_heads(card, ROW_MAIN)
    )
    if not has_summon_rule:
        return 0.0

    # 从召唤规则效果的cost中提取指定卡名
    named_cards_from_summon_rule: set[str] = set()

    for m, full, _atoms in iter_effect_groups_full(card, ROW_MAIN):
        if get_trigger_condition(full) != TriggerCondition.INHERENT_SUMMON:
            continue
        # 从cost scope中提取EXACT_NAME
        for cost in meta_value(full, 'COSTS', []):
            if cost.scope and cost.scope.scope_type == "EXACT_NAME":
                named_cards_from_summon_rule.add(cost.scope.value)
            # 也检查scope_constraints中的EXACT_NAME
            for sc in cost.scope_constraints:
                if sc.scope_type == "EXACT_NAME":
                    named_cards_from_summon_rule.add(sc.value)
        # 从「」中提取精确卡名（MENTIONS_CARD_NAME 原子 cost_exact 列表，替代原文 cost_text 读）
        mentions = meta_value(full, 'MENTIONS_CARD_NAME', None)
        if mentions:
            for name in mentions.get('cost_exact', []):
                named_cards_from_summon_rule.add(name)
        # 也从NAME_REFERENCE声明原子中提取（覆盖cost_text未能捕获的场景）
        for ref in declaration_names(card, "NAME_REFERENCE"):
            named_cards_from_summon_rule.add(ref)

    if not named_cards_from_summon_rule:
        return 0.0

    # 计算最严重的惩罚（取所有指名卡的最小ISD修正）
    worst_penalty = 0.0

    for target_name in named_cards_from_summon_rule:
        if target_name == card.cname:
            continue  # 跳过自身引用

        target_count = sum(1 for c in deck if c.cname == target_name)

        if target_count == 0:
            penalty = -10.0
        elif target_count == 1:
            penalty = -2.0
            # 额外：若目标卡被除外后自身有效果可回收→折扣减轻
            target_card = next((c for c in deck if c.cname == target_name), None)
            if target_card:
                has_recovery = any(
                    a.type in ("RECOVER_FROM_BANISH", "SS_FROM_BANISH",
                               "RECOVER_FROM_EXCLUDED", "SS_SELF_FROM_BANISH")
                    for _, _, atoms in iter_effect_groups_full(target_card, ROW_MAIN)
                    for a in atoms
                )
                if has_recovery:
                    penalty += 1.0  # 部分减免
        elif target_count == 2:
            penalty = -0.5
        else:  # >= 3
            penalty = 0.0

        worst_penalty = min(worst_penalty, penalty)

    return worst_penalty
