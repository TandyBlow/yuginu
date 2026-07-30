"""_preamble — 由 text_parser.py 拆出"""

import re
from typing import Dict, List, Optional
from model.card import (
    Card, CardType, MonsterType, SpellType, Effect, TriggerCondition,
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

def _strip_preamble(text: str, card: Card) -> str:

    """剥离前导句——仅剥离卡片级别的规则声明与召唤条件"""

    for pat in _PREAMBLE_PATTERNS:
        text = re.sub(pat, '', text).strip()

    return text
