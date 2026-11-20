"""_isd_calc — ISD 调度：按卡种分派，主卡组怪兽修正栈走规则表（_isd_rules）"""


from typing import List
from model.card import get_trigger_condition, Card, TriggerCondition, has_declaration, ROW_MAIN, iter_effect_groups_full
from database.card_db import TYPE_MONSTER, TYPE_FUSION, TYPE_SYNCHRO, TYPE_XYZ, TYPE_LINK
from utils import clamp
from ._isd_nm import _isd_non_monster
from ._isd_srs import _isd_summon_rule_self
from ._isd_mdb import _isd_main_deck_base
from ._isd_ed import _isd_extra_deck
from ._isd_rules import apply_isd_rules


def _calculate_isd(card: Card, deck: List[Card], ctx=None) -> float:
    """出场难度 (Inherent Summoning Difficulty)，得分越高越容易出场"""
    if not (card.ctype & TYPE_MONSTER):
        return _isd_non_monster(card, deck)

    if card.ctype & (TYPE_FUSION | TYPE_SYNCHRO | TYPE_XYZ | TYPE_LINK):
        return _isd_extra_deck(card, deck)

    # 主卡组怪兽
    # P53-ARCH-9: SUMMON_RULE_SELF ISD路径
    # 2026-08-11 Type2 拆分：主卡组自召怪兽现为 INHERENT_SUMMON 触发。
    # 2026-08-13 迁移：Type 1 SUMMON_RULE 迁为 CANNOT_SPECIAL_SUMMON_EXCEPT_OWN_METHOD
    # 声明原子（ceffects[0]），不再出现在 row1；Type 2 INHERENT_SUMMON 保留 row1 读取。
    is_summon_rule_self = (
        has_declaration(card, "CANNOT_SPECIAL_SUMMON_EXCEPT_OWN_METHOD")
        or any(
            get_trigger_condition(full) == TriggerCondition.INHERENT_SUMMON
            for _, full, _ in iter_effect_groups_full(card, ROW_MAIN)
        )
    )
    if is_summon_rule_self and has_declaration(card, "CANNOT_NORMAL_SUMMON") and not (card.ctype & (TYPE_FUSION | TYPE_SYNCHRO | TYPE_XYZ | TYPE_LINK)):
        return _isd_summon_rule_self(card, deck)

    base, _isd_tribute_base, _tribute_ease_val = _isd_main_deck_base(card, deck, ctx)

    # ISD 修正栈：声明式规则表（顺序即表序，见 _isd_rules.ISD_RULES）
    base = apply_isd_rules(card, deck, base, _isd_tribute_base, _tribute_ease_val)

    return clamp(base, 1, 10)
