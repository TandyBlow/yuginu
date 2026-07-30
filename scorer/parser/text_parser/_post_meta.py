"""_post_meta — 由 text_parser.py 拆出"""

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

def _default_meta_base_value(meta_type: MetaEffectType) -> float:

    """返回元效果类型的默认base_value

    §2.3.2.1规范：

    - META_SPELL_SPEED_UPGRADE: 3.0~5.0

    - META_SPELL_SPEED_DOWNGRADE: 2.0~3.0

    - META_PROTECTION_GRANT: 1.5~3.5

    - META_ATK_DEF_AURA: 0.5~2.0

    - META_ACTIVATION_TIMING_EXPAND: 2.0~4.0

    - META_COUNTER_PROTECTION: 1.8~3.5

    - META_NEGATION_IMMUNITY_GRANT: 2.0~3.0

    """

    defaults = {

        MetaEffectType.META_SPELL_SPEED_UPGRADE: 3.5,

        MetaEffectType.META_SPELL_SPEED_DOWNGRADE: 2.5,

        MetaEffectType.META_PROTECTION_GRANT: 2.5,

        MetaEffectType.META_ATK_DEF_AURA: 1.0,

        MetaEffectType.META_ACTIVATION_TIMING_EXPAND: 2.5,

        MetaEffectType.META_COUNTER_PROTECTION: 2.5,

        MetaEffectType.META_NEGATION_IMMUNITY_GRANT: 2.5,

    }

    return defaults.get(meta_type, 2.5)

# === surgery extraction: material helpers ===
