"""_metadata_atoms — 效果级语义原子构造：从解析中间态 EffectMeta 折叠元数据原子。

2026-08-15 完整语义模型：EffectMeta 每个结构化字段 → 一个语义原子（is_meta=True），
消费方只从原子读、禁读原文文本。只发非默认值（find_atom 未命中=默认语义）。
由 atomize_effect 折叠点调用，原子 effect_id=所属效果，插在 head 之后。
"""

import re

from model.card import AtomEffect, EffectMeta, TriggerCondition, SummonOrigin

from ._semantic_atoms import detect_semantic_atoms
from ._cond_atoms import GY_CONTENT_ANY_RE


def _extract_inherent_summon_cost(text: str) -> dict:
    """提取 INHERENT_SUMMON 召唤资源成本（结构化 payload）。

    4 正则与 scoring/eff/_summon_rule.calculate_summon_rule_cost 逐字一致（零漂移）：
    模式1 从手卡·卡组/卡组把N只「XX」除外；模式2 从手卡把N只「XX」送去墓地；
    模式3 把自己墓地的「XX」除外；模式4 含解放。仅发命中的字段。
    """
    p = {}
    m = re.search(r'从(?:手卡·卡组|卡组)把(\d+)只「([^」]+)」除外', text)
    if m:
        p['banish_deck_named'] = m.group(2)
    if re.search(r'从手卡把(\d+)只「([^」]+)」送去墓地', text):
        p['send_to_gy_from_hand'] = True
    if re.search(r'把自己墓地的.{0,10}「([^」]+)」除外', text):
        p['banish_own_gy'] = True
    if '解放' in text or 'COST_TRIBUTE' in text:
        p['tribute'] = True
    return p


def _meta_atom(type_: str, payload, eff_id: int, seq: int) -> AtomEffect:
    return AtomEffect(
        type=type_,
        base_value=0.0,
        is_meta=True,
        category="effect_meta",
        declaration_payload=payload,
        effect_id=eff_id,
        seq=seq,
    )


def _is_default(v) -> bool:
    """非默认值才发原子；None/空串/空list/False 视为默认。"""
    if v is None:
        return True
    if v is False:
        return True
    if v == "":
        return True
    if isinstance(v, (list, tuple, set, dict)) and len(v) == 0:
        return True
    return False


def build_metadata_atoms(eff: EffectMeta, card=None) -> list[AtomEffect]:
    """把效果级字段折叠成语义原子序列（每非默认字段一个，is_meta，effect_id=eff.id）。

    seq 从 0 起自增；触发去归一化已由 TRIGGER 原子承担（头 payload 不再依赖）。
    card 供 Step A-5 语义原子按卡类型门控（仅仪式怪兽发 RITUAL_MATERIAL_SOURCE_RESTRICTION）。
    """
    atoms: list[AtomEffect] = []
    i = 0

    def a(type_: str, payload):
        nonlocal i
        atoms.append(_meta_atom(type_, payload, eff.id, i))
        i += 1

    # 选发/必发恒发（角色4；6 消费端全 meta_value('MANDATORY', False) 缺省，加显式 False 零漂移）
    a("MANDATORY", eff.is_mandatory)
    # 是否入连锁（角色5；spell_speed>0=发动入连锁，PASSIVE/固有特召=0 不入连锁）
    # 全池审计#6: PASSIVE 类触发（持续效果）不入连锁，即使 spell_speed>0（陷阱/速攻的持续效果）
    a("CHAIN", eff.spell_speed > 0 and eff._trigger_condition not in (
        TriggerCondition.PASSIVE, TriggerCondition.PASSIVE_SUBSTITUTE,
        TriggerCondition.PASSIVE_CONDITIONAL_SELF_RESTRICTION,
        TriggerCondition.PASSIVE_CONDITIONAL_SELF_DESTROY,
        TriggerCondition.PASSIVE_META_GRANT, TriggerCondition.PENDULUM_SCALE_PASSIVE,
    ))
    if not _is_default(eff.is_quick_effect):
        a("QUICK_EFFECT", eff.is_quick_effect)
    if eff.spell_speed != 1:
        a("SPELL_SPEED", eff.spell_speed)
    if not _is_default(eff.timing_word):
        a("TIMING_WORD", eff.timing_word)
    if not _is_default(eff.targets_how):
        a("TARGETS_HOW", eff.targets_how)
    if not _is_default(eff.is_one_time_use):
        a("ONE_TIME_USE", eff.is_one_time_use)
    if not _is_default(eff.triggered_passive):
        a("TRIGGERED_PASSIVE", eff.triggered_passive)
    if not _is_default(eff.activation_source):
        a("ACTIVATION_SOURCE", eff.activation_source)
    if not _is_default(eff.passive_zone):
        a("PASSIVE_ZONE", eff.passive_zone)
    if not _is_default(eff.is_negation_immune):
        a("NEGATION_IMMUNE", eff.is_negation_immune)
    if not _is_default(eff.costs):
        a("COSTS", eff.costs)
    for lock in eff.self_lock:
        a("SELF_LOCK", lock)
    # ANY=无要求（消费端默认），原文没写来源时不发原子
    if eff.summon_origin_requirement not in (None, SummonOrigin.ANY):
        a("SUMMON_ORIGIN_REQUIREMENT", eff.summon_origin_requirement)
    if not _is_default(eff.summon_material_condition):
        a("SUMMON_MATERIAL_CONDITION", eff.summon_material_condition)
    if not _is_default(eff.conditional_amplification):
        a("CONDITIONAL_AMPLIFICATION", eff.conditional_amplification)
    if not _is_default(eff.conditional_enhancement):
        a("CONDITIONAL_ENHANCEMENT", eff.conditional_enhancement)
    if not _is_default(eff.aggregation_mode):
        a("AGGREGATION_MODE", eff.aggregation_mode)
    if not _is_default(eff.conditional_effect_grant):
        a("CONDITIONAL_EFFECT_GRANT", eff.conditional_effect_grant)
    if not _is_default(eff.no_sequential_discount):
        a("NO_SEQUENTIAL_DISCOUNT", eff.no_sequential_discount)
    if not _is_default(eff.isd_modifier):
        a("ISD_MODIFIER", eff.isd_modifier)
    if not _is_default(eff.conditional_groups):
        a("CONDITIONAL_GROUPS", eff.conditional_groups)
    if not _is_default(eff.activation_state_class):
        a("ACTIVATION_STATE_CONDITION", eff.activation_state_class)
    if not _is_default(eff.optional_alt_cost):
        a("OPTIONAL_ALT_COST", eff.optional_alt_cost)
    if not _is_default(eff.conditional_choice_upgrade):
        a("CONDITIONAL_CHOICE_UPGRADE", eff.conditional_choice_upgrade)
    # 阶段5 切片4: INHERENT_SUMMON 固有自召的召唤资源成本（结构化语义，替代原文；
    # 4 正则与 eff/_summon_rule 逐字一致，打分端读 payload 免原文扫描）
    if eff._trigger_condition == TriggerCondition.INHERENT_SUMMON:
        _isc = _extract_inherent_summon_cost(eff.effect_text or '')
        if _isc:
            a("INHERENT_SUMMON_COST", _isc)
    # 4b-8: GY 目标守卫（_cond_table TARGETS_HOW 循环 continue 的 1:1 复刻；join 顺序
    # [condition_text, cdesc] 逐字一致。仅 ROW_MAIN 消费；pend/被滤组原子无消费方无害）
    if GY_CONTENT_ANY_RE.search(' '.join(filter(None, [eff.condition_text, (card.cdesc or '') if card else '']))):
        a("GY_CONTENT_MENTION", True)
    for _type, _payload in detect_semantic_atoms(eff, card):  # Step A-5: 其余声明原子
        a(_type, _payload)
    return atoms
