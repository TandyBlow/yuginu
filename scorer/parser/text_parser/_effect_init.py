"""_effect_init — effect initialization: rule detection, EffectMeta creation, trigger_condition"""
import re
from typing import Optional
from model.card import Card, EffectMeta, TriggerCondition
T = TriggerCondition
from parser.trigger_detector import (
    detect_rule_declaration, detect_trigger,
    build_alternative_trigger, parse_effect_parts,
)

def _apply_effect_init(card: Card, text: str, eid: int):
    """Initialize EffectMeta object with rule/trigger detection.

    Returns (eff, is_final). If is_final is True, caller should return eff as-is
    (eff may be a rule, None for skipped non-effect text, or an EffectMeta with
    NAME_TREATED_AS trigger that needs no further processing).
    """
    if not text.strip():
        return None, True

    # 规则声明
    rule = detect_rule_declaration(text, card)
    if rule:
        rule.id = eid
        return rule, True

    # §2.4.1.9: NAME_TREATED_AS_ARCHETYPE / NAME_TREATED_AS_SPECIFIC_CARD 非效果，不生成 EffectMeta
    if re.search(r'(?:在)?规则上也当作(?:「[^」]+」卡?[、，]?)+使用', text):
        # 若文本还含有效果关键词（才能发动等），说明是效果+规则声明的混合文本，不应丢弃
        if not re.search(r'才能发动', text):
            return None, True
    if re.search(r'(?:这张卡的卡名(?:只要在[^存]*存在)?|卡名只要在[^存]*存在)当作「[^」]+」使用', text):
        return None, True

    eff = EffectMeta(id=eid, effect_text=text)

    # 分段条件/效果文本
    parse_effect_parts(eff, text)

    # 阶段0语义盘点（P22）: 发动状态条件分类——类别在 estimate_P_state 的输入
    # （condition+effect，无空格）上按 MUTUAL>EXTRA>ATTRIBUTE 优先顺位判定，替代旧
    # bool+打分端原文文本读。门控（是否发 ACTIVATION_STATE_CONDITION 原子）逐字复刻
    # 旧 bool 检测：_check_text（condition 非空拼 ' '，空则回退原始 text）三正则任一命中。
    _check_text = eff.condition_text + ' ' + eff.effect_text if eff.condition_text else text
    _gate = ('互相连接状态' in _check_text or '额外连接状态' in _check_text
             or re.search(r'场上有.*属性怪兽存在的场合', _check_text))
    if _gate:
        _est = eff.condition_text + eff.effect_text
        if '互相连接状态' in _est:
            eff.activation_state_class = 'MUTUAL_LINKED'
        elif '额外连接状态' in _est:
            eff.activation_state_class = 'EXTRA_LINKED'
        elif '属性怪兽存在的场合' in _est:
            for _a in ('光', '暗', '地', '水', '炎', '风', '神'):
                if _a in _est:
                    eff.activation_state_class = f'ATTRIBUTE_ON_FIELD:{_a}'
                    break
            else:
                eff.activation_state_class = 'ATTRIBUTE_ON_FIELD'
        else:
            eff.activation_state_class = 'UNCLASSIFIED'  # 门命中但 estimate 无关键词 → 0.35

    # P47: AlternativeTrigger 优先级高于 ON_FLIP 和 ON_* (§2.4.3)
    alt = build_alternative_trigger(text, card)
    if alt:
        eff._alternative_trigger = alt
        eff._trigger_condition = T.ON_ANY  # AlternativeTrigger 覆盖具体触发条件
        # §2.3 行755: fallback字段 = 总窗口最大的子选项的枚举（向后兼容）
        # trigger_condition保持 ON_ANY（alt-trigger sentinel，多个消费方依赖）
        if alt.triggers:
            largest = max(alt.triggers, key=lambda op: op.timing_window)
            try:
                eff._alt_largest_window_enum = T[largest.trigger_condition]
            except KeyError:
                eff._alt_largest_window_enum = None
    else:
        # 触发条件 — 使用原始文本（含"才能发动"等分割关键词）
        eff._trigger_condition = detect_trigger(text, card)

    if eff._trigger_condition in (T.NAME_TREATED_AS_ARCHETYPE, T.NAME_TREATED_AS_SPECIFIC_CARD):
        return eff, True

    return eff, False
