"""_use_restriction — USE_RESTRICTION 素材使用限制惩罚（从 icp/_restriction 迁入）。

acc.md §4.3 (1939-1955): use_restriction_penalty 属 ACC COND 维度。
2026-08-13 迁入：框架定义该惩罚在 ACC §4.3，原代码误算进 ICP 总分。
conflict 语义对齐 acc.md:1953: count_cards_that_cannot_use_C_as_material(D)/len(D)。
"""

from typing import List, Optional

from model.card import (
    Card, TriggerCondition, get_trigger_condition, ROW_MAIN, iter_effect_groups_full, declaration_atoms_by_type,
)
from probability_tables import DURATION_MODIFIERS

# 可能把 C 作为素材消费的额外卡组召唤原子（近似 D 中"能用 C 当素材"的卡）
_SUMMON_ATOMS = frozenset({
    "SS_FROM_EXTRA_DECK", "FUSION_SUMMON", "SYNCHRO_SUMMON",
    "XYZ_SUMMON", "LINK_SUMMON",
})


def _use_restriction_penalty(card: Card, deck: Optional[List[Card]]) -> float:
    """acc.md §4.3: USE_RESTRICTION 使用方式限制惩罚
    惩罚 = base_penalty × conflict_ratio × duration_modifier
    基础 = 0.5 + 0.2×禁止方式数（acc.md §4.3 公式）
    conflict = D 中可能使用 C 作为素材的卡数 / len(D)（acc.md:1953，count_cards 语义）

    区分两类USE_RESTRICTION:
    1) 禁止型: "不能作为...素材" — 卡牌不能被用作素材，全额惩罚
    2) 条件约束型: "作为...素材...必须是" — 卡牌可以用作素材，但有条件，极低惩罚
    """
    total_penalty = 0.0
    # 2026-08-13 迁移：USE_RESTRICTION 从 row1 Effect 迁为 ceffects[0] 声明原子，
    # 遍历 declaration_atoms_by_type(card, "USE_RESTRICTION")，payload 携带限制原文
    # 与 duration（parser 侧已剥离条件从句，文本与旧 row1 effect_text 一致）。
    for atom in declaration_atoms_by_type(card, "USE_RESTRICTION"):
        payload = atom.declaration_payload
        text = payload.text if payload else ""
        # 禁止型: 卡牌不能被用作某种素材
        forbidden_methods = 0
        for kw in ['同调素材', '融合素材', '超量素材', '链接素材', 'XYZ素材',
                    '同调召唤', '融合召唤', '超量召唤', '链接召唤', '连接召唤']:
            if kw in text:
                forbidden_methods += 1
        base_penalty = 0.5 + 0.2 * max(forbidden_methods, 1)
        # 冲突率：D 中可把 C 当素材消费的卡数 / len(D)（acc.md:1953）
        conflict = 0.0
        if deck:
            for other in deck:
                if other.cname == card.cname:
                    continue
                for _, full, atoms in iter_effect_groups_full(other, ROW_MAIN):
                    tc_name = get_trigger_condition(full).name if hasattr(get_trigger_condition(full), 'name') else ''
                    # 2026-08-13 迁移：SUMMON_RULE 已为声明原子（不进 row1），跳过只需 INHERENT_SUMMON/RITUAL_CONDITION
                    if tc_name in ("INHERENT_SUMMON", "RITUAL_CONDITION"):
                        continue
                    if any(a.type in _SUMMON_ATOMS for a in atoms):
                        conflict += 1.0
                        break  # count_cards 语义：每卡只计一次
            conflict = conflict / max(len(deck), 1)
        else:
            conflict = 0.5  # 无deck时使用默认值
        duration_mod = DURATION_MODIFIERS.get(payload.duration if payload else "PERMANENT", 1.0)
        total_penalty -= base_penalty * conflict * duration_mod
    return total_penalty
