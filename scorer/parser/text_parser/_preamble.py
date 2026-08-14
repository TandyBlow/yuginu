"""_preamble — 由 text_parser.py 拆出"""

import re
from typing import Dict, List, Optional
from model.card import (
    Card, EffectMeta, TriggerCondition,
    FrequencyRestriction, ActivationSource, AtomEffect, MetaEffectType,
    OptionalAlternativeActivationCost, ConditionalChoiceUpgrade,
    ConditionalEffectGrant, CostAtom, MaterialCondition, MaterialConditionType,
    ScopeCondition,
    SummonMaterialCondition,
    RelationalConstraint, RelationalConstraintType,
    MaterialRequirement,
)
T = TriggerCondition  # shorthand

from ._patterns import _PREAMBLE_PATTERNS
from ._patterns_summon_procedure import _PREAMBLE_PATTERNS_SUMMON_PROCEDURE

# 2026-08-11 SUMMON_RULE Type1/Type2 拆分：主卡组怪兽的固有自召句（INHERENT_SUMMON）
# 放行走分段；额外卡组怪兽（融合/同调/超量/链接）的召唤手续是入场条件，仍剥离。
from database.card_db import TYPE_MONSTER, TYPE_FUSION, TYPE_SYNCHRO, TYPE_XYZ, TYPE_LINK


def _strip_preamble(text: str, card: Card) -> str:

    """剥离前导句——仅剥离卡片级别的规则声明与召唤条件"""

    for pat in _PREAMBLE_PATTERNS:
        text = re.sub(pat, '', text).strip()

    is_main_deck_monster = bool(
        card.ctype & TYPE_MONSTER
        and not (card.ctype & (TYPE_FUSION | TYPE_SYNCHRO | TYPE_XYZ | TYPE_LINK))
    )
    if not is_main_deck_monster:
        for pat in _PREAMBLE_PATTERNS_SUMMON_PROCEDURE:
            text = re.sub(pat, '', text).strip()

    return text
