"""_post_activation — 由 text_parser.py 拆出"""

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

def _extract_activation_source(text: str, eff: Effect) -> ActivationSource:

    """从效果文本推断效果发动源位置

    P49-FIX-1: 10层优先级规则——从条件子句/trigger_condition推断区域

    """

    # 规则1: "这张卡在墓地存在的状态" → GY

    if re.search(r'这张卡在墓地存在的状态', text):

        return ActivationSource.GY

    # 规则2: "这张卡在除外状态" → BANISH

    if re.search(r'这张卡在除外状态', text):

        return ActivationSource.BANISH

    # 规则3: "这张卡在手卡存在" → HAND

    if re.search(r'这张卡在手卡存在', text):

        return ActivationSource.HAND

    # 规则4: trigger_condition → GY

    if eff.trigger_condition in (TriggerCondition.CONDITIONAL_IGNITION_FROM_GY,):

        return ActivationSource.GY

    # 规则5: trigger_condition → BANISH

    if eff.trigger_condition in (TriggerCondition.CONDITIONAL_IGNITION_FROM_BANISH,):

        return ActivationSource.BANISH

    # 规则6: trigger_condition → HAND

    if eff.trigger_condition in (TriggerCondition.CONDITIONAL_IGNITION_FROM_HAND, TriggerCondition.IGNITION_FROM_HAND):

        return ActivationSource.HAND

    # 规则7: trigger_condition → PENDULUM_ZONE

    if eff.trigger_condition in (TriggerCondition.IGNITION_FROM_PENDULUM_ZONE,

                                  TriggerCondition.CONDITIONAL_IGNITION_FROM_PENDULUM_ZONE):

        return ActivationSource.PENDULUM_ZONE

    # 规则8: 额外卡组召唤触发→EXTRA_DECK（从额外卡组出场后触发）

    if eff.trigger_condition in (TriggerCondition.ON_SYNCHRO_SUMMON, TriggerCondition.ON_FUSION_SUMMON,

                                  TriggerCondition.ON_XYZ_SUMMON, TriggerCondition.ON_LINK_SUMMON,

                                  TriggerCondition.ON_RITUAL_SUMMON):

        if '这张卡' in text:

            return ActivationSource.EXTRA_DECK

    # 规则9: "这张卡在怪兽区域存在" → FIELD

    if re.search(r'(?:这张卡|此卡)在怪兽区域存在', text):

        return ActivationSource.FIELD

    # 规则10: 默认回退 → FIELD

    return ActivationSource.FIELD

# ===== 卡名级频率声明前导句提取（§2.6） =====
