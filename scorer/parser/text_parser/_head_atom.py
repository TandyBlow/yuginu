"""_head_atom — EFFECT_HEAD 原子构造：效果级字段折叠进 head payload + TRIGGER 原子同步。

2026-08-15 原子化：每效果组一个 EFFECT_HEAD 原子（is_meta=True），declaration_payload 装
EffectMeta 结构体（效果级字段）；trigger_condition/trigger_decl 从 TRIGGER_* 原子去归一化，
与 _trigger_access 读法一致。由 parser 折叠点（atomize_effect / segment_card）调用。
"""

from model.card import AtomEffect, EffectMeta, TriggerDecl


def _effect_to_meta(eff: EffectMeta) -> EffectMeta:
    """从解析中间态 EffectMeta 提取效果级字段结构体（EFFECT_HEAD payload）。

    刻意不带 atoms（粒度原子是行内平铺兄弟）与解析期私有槽；trigger 从 TRIGGER 原子去归一化。
    """
    return EffectMeta(
        id=eff.id,
        condition_text=eff.condition_text,
        cost_text=eff.cost_text,
        effect_text=eff.effect_text,
        optional_effect_text=eff.optional_effect_text,
        is_mandatory=eff.is_mandatory,
        is_quick_effect=eff.is_quick_effect,
        spell_speed=eff.spell_speed,
        timing_word=eff.timing_word,
        targets_how=eff.targets_how,
        is_one_time_use=eff.is_one_time_use,
        triggered_passive=eff.triggered_passive,
        self_lock=eff.self_lock,
        summon_origin_requirement=eff.summon_origin_requirement,
        summon_material_condition=eff.summon_material_condition,
        costs=eff.costs,
        activation_source=eff.activation_source,
        conditional_amplification=eff.conditional_amplification,
        conditional_enhancement=eff.conditional_enhancement,
        amplification_original_text=eff.amplification_original_text,
        aggregation_mode=eff.aggregation_mode,
        passive_zone=eff.passive_zone,
        is_negation_immune=eff.is_negation_immune,
        conditional_effect_grant=eff.conditional_effect_grant,
        no_sequential_discount=eff.no_sequential_discount,
        isd_modifier=eff.isd_modifier,
        conditional_groups=eff.conditional_groups,
        activation_state_class=eff.activation_state_class,
        optional_alt_cost=eff.optional_alt_cost,
        conditional_choice_upgrade=eff.conditional_choice_upgrade,
        trigger_condition=eff._trigger_condition,
        trigger_decl=TriggerDecl(
            compound_trigger=eff._compound_trigger,
            alternative_trigger=eff._alternative_trigger,
            alt_largest_window_enum=eff._alt_largest_window_enum,
            trigger_constraint=eff._trigger_constraint,
            trigger_subject=eff._trigger_subject,
            on_targeted_sub_type=eff._on_targeted_sub_type,
            on_destroyed_combine_effect_battle=eff._on_destroyed_combine_effect_battle,
            float_leave_key=eff._float_leave_key,
            main_phase_scope=eff._main_phase_scope,
            chain_link_above=eff._chain_link_above,
        ),
    )


def _build_trigger_atom(eff: EffectMeta) -> AtomEffect:
    """构造效果的 TRIGGER_<NAME> 原子：从公共字段折叠整个触发家族进 TriggerDecl payload。

    主枚举编码在原子类型名（单真源）；payload 装 compound/alt/constraint/subject 等结构。
    """
    return AtomEffect(
        type="TRIGGER_" + eff._trigger_condition.name,
        base_value=0.0,
        is_meta=True,
        category="trigger",
        declaration_payload=TriggerDecl(
            compound_trigger=eff._compound_trigger,
            alternative_trigger=eff._alternative_trigger,
            alt_largest_window_enum=eff._alt_largest_window_enum,
            trigger_constraint=eff._trigger_constraint,
            trigger_subject=eff._trigger_subject,
            on_targeted_sub_type=eff._on_targeted_sub_type,
            # Step A: 文本启发式字段（_trigger_heuristics 填槽）
            on_destroyed_combine_effect_battle=eff._on_destroyed_combine_effect_battle,
            float_leave_key=eff._float_leave_key,
            main_phase_scope=eff._main_phase_scope,
            chain_link_above=eff._chain_link_above,
        ),
    )


def _effect_to_head_atom(eff: EffectMeta) -> AtomEffect:
    """构造效果的 EFFECT_HEAD 原子：效果级字段结构体作 payload（trigger 去归一化）。"""
    return AtomEffect(
        type="EFFECT_HEAD",
        base_value=0.0,
        is_meta=True,
        category="effect_meta",
        declaration_payload=_effect_to_meta(eff),
    )


def _replace_effect(eff: EffectMeta, **kw) -> EffectMeta:
    """复制 EffectMeta（保留 init=False 私有槽，dataclasses.replace 会丢）并更新字段。纯函数，不改原对象。"""
    new = EffectMeta.__new__(EffectMeta)
    new.__dict__ = dict(eff.__dict__)
    for k, v in kw.items():
        setattr(new, k, v)
    return new
