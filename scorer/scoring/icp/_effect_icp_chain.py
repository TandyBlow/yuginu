"""_effect_icp_chain — 频率/代价/入连锁/时机词 因子。

频率：FREQUENCY_RESTRICTION 原子在→其 base_value（=查表值）；
      原子缺（无限制）→ 永续效果×1.0（不作响应），否则×2.0。
代价：COSTS 原子 → 每个 CostAtom 查代价因子表，连乘；无代价→1.0。
入连锁：CHAIN 原子 True→×1.0，False→×2.0（不入连锁更可靠）。
时机词：TIMING_WORD 时/之际→0.5，场合→1.0。
"""

from model.card import get_trigger_condition, TriggerCondition
from probability_tables import TIMING_WORD

# 永续/连续效果触发族（频率原子缺失时频率因子=1.0，不乘）
_PASSIVE_FAMILY = frozenset({
    TriggerCondition.PASSIVE, TriggerCondition.PASSIVE_SUBSTITUTE,
    TriggerCondition.PASSIVE_META_GRANT, TriggerCondition.PASSIVE_CONDITIONAL_SELF_RESTRICTION,
    TriggerCondition.PASSIVE_CONDITIONAL_SELF_DESTROY, TriggerCondition.PENDULUM_SCALE_PASSIVE,
    TriggerCondition.AUTO_APPLY_ON_SUMMON, TriggerCondition.AUTO_APPLY_FLAG_THEN_TRIGGER,
    TriggerCondition.FIELD_ARCHETYPE_LIMIT, TriggerCondition.NAME_ON_FIELD_LIMIT,
    TriggerCondition.CARD_TYPE_ON_FIELD_LIMIT, TriggerCondition.RITUAL_CONDITION,
    TriggerCondition.USE_FACILITATION, TriggerCondition.SUMMON_RULE,
})

# 代价因子表（2026-08-17 用户裁决：全改 1.0——cost 卡差已归 EFF 管（±1 规则），ICP 不再折扣成本。
# 表保留仅为映射文档；实际 _cost_value 恒 1.0）
COST_MULT: dict[str, float] = {
    'COST_DISCARD': 1.0, 'COST_SEND_SELF_TO_GY_FROM_HAND': 1.0, 'COST_SEND_SELF_TO_GY': 1.0,
    'COST_TRIBUTE': 1.0, 'COST_TRIBUTE_SELF': 1.0,
    'COST_TRIBUTE_THRESHOLD': 1.0, 'COST_TRIBUTE_VARIABLE': 1.0,
    'COST_LP': 1.0, 'COST_SELF_LP_HALF': 1.0,
    'COST_BANISH_SELF': 1.0, 'COST_BANISH_SELF_FROM_FIELD': 1.0, 'COST_BANISH_SELF_FROM_GY': 1.0,
    'COST_BANISH': 1.0, 'COST_BANISH_FROM_HAND': 1.0, 'COST_BANISH_FROM_DECK_NAMED': 1.0,
    'COST_DISCARD_SPECIFIC': 1.0, 'COST_DISCARD_WITH_ATTRIBUTE': 1.0,
    'COST_DISCARD_WITH_RACE': 1.0, 'COST_DISCARD_WITH_ARCHETYPE': 1.0,
    'COST_DISCARD_WITH_TYPE': 1.0,
    'COST_SEND_TO_GY': 1.0, 'COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY': 1.0,
    'COST_RETURN_TO_HAND': 1.0, 'COST_DESTROY_OWN': 1.0, 'COST_REMOVE_COUNTERS': 1.0,
    'COST_DETACH_XYZ_MATERIAL': 1.0, 'COST_DETACH_XYZ_MATERIAL_MULTI': 1.0,
    'COST_FUSION_MATERIAL_HAND': 1.0, 'COST_FUSION_MATERIAL_FIELD': 1.0,
    'COST_FUSION_MATERIAL_DECK': 1.0, 'COST_SYNCHRO_MATERIAL_HAND': 1.0,
    'COST_SYNCHRO_MATERIAL_FIELD': 1.0, 'COST_XYZ_MATERIAL_FIELD': 1.0,
    'COST_LINK_MATERIAL_FIELD': 1.0,
    '_DEFAULT': 1.0,
}


def _freq_atom_value(atom) -> float:
    """FREQUENCY_RESTRICTION 原子的 base_value 即查表值（parser 填）。"""
    return atom.base_value if atom.base_value else 1.0


def _freq_default(full) -> float:
    """频率原子缺（无限制）：永续→1.0，否则→2.0。"""
    tc = get_trigger_condition(full)
    if tc in _PASSIVE_FAMILY:
        return 1.0
    return 2.0


def _cost_value(atom) -> float:
    """COSTS 原子 → 各 CostAtom 代价因子连乘。"""
    costs = atom.declaration_payload or []
    if not costs:
        return 1.0
    mult = 1.0
    for c in costs:
        mult *= COST_MULT.get(getattr(c, 'type', ''), COST_MULT['_DEFAULT'])
    return mult


def _chain_mult(full) -> float:
    """入连锁因子：固有自召(不入连锁·无法被效果无效)→2.0；其余(入连锁/永续)→1.0。

    永续效果不关注是否入连锁（用户 2026-08-16），故不入连锁只对 INHERENT_SUMMON 生效。
    """
    tc = get_trigger_condition(full)
    return 2.0 if tc == TriggerCondition.INHERENT_SUMMON else 1.0


def _timing_word_value(atom) -> float:
    """TIMING_WORD 原子：时/之际→0.5，场合→1.0。"""
    tw = atom.declaration_payload
    key = tw.name if hasattr(tw, 'name') else 'IF'
    return TIMING_WORD.get(key, 1.0)
