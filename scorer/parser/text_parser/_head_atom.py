"""_head_atom — TRIGGER 原子构造 + EffectMeta 复制。

2026-08-15 完整语义模型：EFFECT_HEAD 已删除（效果级字段由元数据原子承载），本模块保留
_build_trigger_atom（TRIGGER_<NAME> 触发原子，含触发家族 payload）与 _replace_effect
（保留 init=False 私有槽的 EffectMeta 复制）。
"""

from model.card import AtomEffect, EffectMeta, TriggerDecl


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
            # 2026-08-16 阶段B: 触发三元组
            response_target_types=eff._response_target_types,
            content_filters=eff._content_filters,
            player_side=eff._player_side,
            condition_exclusions=eff._condition_exclusions,
            # 阶段B+: 条件轴值
            event_value=eff._event_value,
            constraint_value=eff._constraint_value,
            player_value=eff._player_value,
        ),
    )


def _replace_effect(eff: EffectMeta, **kw) -> EffectMeta:
    """复制 EffectMeta（保留 init=False 私有槽，dataclasses.replace 会丢）并更新字段。纯函数，不改原对象。"""
    new = EffectMeta.__new__(EffectMeta)
    new.__dict__ = dict(eff.__dict__)
    for k, v in kw.items():
        setattr(new, k, v)
    return new
