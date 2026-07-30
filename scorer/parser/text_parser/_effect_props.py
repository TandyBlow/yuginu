"""_effect_props — IGNITION boundary, spell_speed, timing, summon conditions, trigger_constraint, self-summon trigger"""
import re
from typing import Optional
from model.card import (
    Card, Effect, TriggerCondition, FrequencyRestriction,
    SummonOrigin, ScopeCondition, SummonMaterialCondition,
)
T = TriggerCondition
from parser.trigger_detector import (
    spell_speed, timing_word, is_mandatory, is_quick_effect,
    frequency, targeting, trigger_constraint,
)
from parser.regex_library import REGEX_ZH as _REGEX_ZH

def _apply_effect_props(eff: Effect, card: Card, text: str, eid: int) -> None:
    """Apply effect properties: spell_speed, timing, frequency, summon conditions,
    trigger_constraint, self-summon trigger scope."""

    # §2.4.1.7: IGNITION边界——cost含"手卡"来源 且 无显式位置声明
    # 例: "把手卡·场上的这张卡送去墓地才能发动"→IGNITION+isd_modifier
    if eff.trigger_condition == T.IGNITION:
        has_hand_cost = bool(re.search(r'把手卡[^，。]*?(?:送去墓地|解放|除外|丢弃|回到|返回)', text))
        has_explicit_position = bool(re.search(r'(?:这张卡|此卡)(?:在手卡|在墓地|在除外|在灵摆)', text))
        if has_hand_cost and not has_explicit_position:
            eff.isd_modifier = "can_activate_from_hand"

    # 效果属性
    eff.spell_speed = spell_speed(eff, card, text)
    eff.timing_word = timing_word(text)
    eff.is_mandatory = is_mandatory(text, eff.trigger_condition)
    eff.is_quick_effect = is_quick_effect(text)
    eff.frequency_restriction = frequency(text, card)

    if eff.frequency_restriction in (
        FrequencyRestriction.ONE_TIME_USE,
    ):
        eff.is_one_time_use = True

    # P5-FIX: 效果自身抗性——"这个效果不会被无效化" / "this effect cannot be negated"
    if re.search(r'这个效果不会被无效化|this effect cannot be negated', text, re.IGNORECASE):
        eff.is_negation_immune = True

    eff.targets_how = targeting(text)

    # === 召唤方式条件（summon_origin_requirement）===
    # 检查效果文本中的召唤方式条件，匹配时设置 summon_origin_requirement
    if eff.summon_origin_requirement == SummonOrigin.ANY:
        _summon_origin_patterns = [
            ('RITUAL_SUMMONED', SummonOrigin.RITUAL_SUMMONED),
            ('FUSION_SUMMONED', SummonOrigin.FUSION_SUMMONED),
            ('SYNCHRO_SUMMONED', SummonOrigin.SYNCHRO_SUMMONED),
            ('XYZ_SUMMONED', SummonOrigin.XYZ_SUMMONED),
            ('LINK_SUMMONED', SummonOrigin.LINK_SUMMONED),
            ('SPECIAL_SUMMONED_FROM_EXTRA', SummonOrigin.SPECIAL_SUMMONED_FROM_EXTRA),
            ('NORMAL_SUMMONED', SummonOrigin.NORMAL_SUMMONED),
            ('SPECIAL_SUMMONED_BY_OWN_RULE', SummonOrigin.SPECIAL_SUMMONED_BY_OWN_RULE),
        ]
        for _key, _origin in _summon_origin_patterns:
            _pat = _REGEX_ZH.get(_key)
            if _pat and re.search(_pat, text):
                eff.summon_origin_requirement = _origin
                break

    # === 召唤素材条件（summon_material_condition）===
    # 检测"只使用XX怪兽作仪式/融合/同调召唤的这张卡"模式
    if eff.summon_material_condition is None:
        _material_patterns = [
            ('ALL_RITUAL_MATERIAL', 'ALL_RITUAL_MONSTERS', None),
            ('ALL_NORMAL_MATERIAL', 'ALL_NORMAL_MONSTERS', None),
            ('ALL_EFFECT_MATERIAL', 'ALL_EFFECT_MONSTERS', None),
            ('ALL_ARCHETYPE_MATERIAL', 'ALL_ARCHETYPE', 1),
        ]
        for _key, _filter_type, _val_group in _material_patterns:
            _pat = _REGEX_ZH.get(_key)
            if _pat:
                _m = re.search(_pat, text)
                if _m:
                    _filter_value = _m.group(_val_group) if _val_group is not None else None
                    eff.summon_material_condition = SummonMaterialCondition(
                        material_filter_type=_filter_type,
                        filter_value=_filter_value,
                    )
                    break

    eff.trigger_constraint = trigger_constraint(text)

    # P53008933-FIX: 自召唤触发→TRIGGER_SOURCE_SCOPE(EXACT_NAME)
    # 当触发效果使用「这张卡召唤·特殊召唤的场合」等自主语模式时，
    # 添加TRIGGER_SOURCE_SCOPE约束，使TI仅匹配此卡自身召唤事件，
    # 防止TI膨胀（将泛用监听者误算为可被任意召唤触发）。
    _SELF_SUMMON_TCS = frozenset({
        T.ON_SUMMON, T.ON_SPECIAL_SUMMON, T.ON_NORMAL_SUMMON,
        T.ON_FLIP_SUMMON, T.ON_RITUAL_SUMMON, T.ON_FUSION_SUMMON,
        T.ON_SYNCHRO_SUMMON, T.ON_XYZ_SUMMON, T.ON_LINK_SUMMON,
        T.ON_PENDULUM_SUMMON,
    })
    if eff.trigger_condition in _SELF_SUMMON_TCS:
        if (re.search(r'这张卡[^，。\n]{0,20}?(?:召唤·特殊召唤|召唤·反转|召唤|通常召唤|特殊召唤|仪式召唤|融合召唤|同调召唤|超量召唤|链接召唤|连接召唤|灵摆召唤).{0,5}(?:的场合|时|的回合)', text)
            # P60187739-FIX: effect-body self-summon (e.g. 自己对怪兽的召唤成功的回合，这张卡可以从手卡特殊召唤)
            or re.search(r'这张卡[^，。\n]{0,30}(?:从手卡|从墓地|从卡组|从额外卡组)[^，。\n]{0,15}特殊召唤', text)
            # P69303178-FIX: anaphoric self-summon (e.g. 这个方法召唤的场合 — refers to self-summon method from previous sentence)
            or re.search(r'这个方法(?:召唤|特殊召唤|通常召唤|仪式召唤|融合召唤|同调召唤|超量召唤|链接召唤|连接召唤|灵摆召唤).{0,5}(?:的场合|时)', text)
            # P70975131-FIX: self-summon with result complement "成功" (e.g. "这张卡特殊召唤成功的自己回合の结束阶段")
            # "成功" as verb complement adds 2+ chars after verb, pushing "回合" past the .{0,5} bound above
            or re.search(r'这张卡[^，。\n]{0,30}?(?:召唤·特殊召唤|召唤|通常召唤|特殊召唤|仪式召唤|融合召唤|同调召唤|超量召唤|链接召唤|连接召唤|灵摆召唤)成功[的]', text)):
            _existing = eff.trigger_constraint
            _has_tss = _existing and getattr(_existing, 'constraint_type', '') == 'TRIGGER_SOURCE_SCOPE'
            if not _has_tss:
                from model.card import TriggerConstraint as TC
                eff.trigger_constraint = TC(
                    constraint_type='TRIGGER_SOURCE_SCOPE',
                    scope=ScopeCondition(scope_type='EXACT_NAME', value=card.name)
                )
