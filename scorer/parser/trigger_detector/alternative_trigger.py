"""alternative_trigger — 由 trigger_detector.py 拆出"""

from database.card_db import TYPE_SPELL, TYPE_TRAP
import re
from typing import Optional, Callable
from dataclasses import dataclass, field
from model.card import (Card, EffectMeta, TriggerCondition as TC, FrequencyRestriction, TimingWord, TargetType, TriggerConstraint, CompoundTrigger, AlternativeTrigger, TriggerOption, TriggerRelation, ScopeCondition)
from ._registry import detect_trigger
from .effect_attributes import is_quick_effect

def _resolve_alt_trigger_condition(sub_text: str, card: Optional[Card] = None) -> Optional[TC]:
    """对AlternativeTrigger的子段文本进行触发条件判定
    先尝试完整detect_trigger，若失败则回退到关键词推断。
    """
    if card is not None:
        tc = detect_trigger(sub_text, card)
        if tc is not None and tc != TC.UNKNOWN:
            return tc
    # 回退：基于关键词推断
    if '召唤' in sub_text:
        if '通常召唤' in sub_text:
            return TC.ON_NORMAL_SUMMON
        if '反转召唤' in sub_text or '反转' in sub_text:
            return TC.ON_FLIP_SUMMON
        if '灵摆召唤' in sub_text:
            return TC.ON_PENDULUM_SUMMON
        if '同调召唤' in sub_text:
            return TC.ON_SYNCHRO_SUMMON
        if '融合召唤' in sub_text:
            return TC.ON_FUSION_SUMMON
        if '超量召唤' in sub_text or 'XYZ召唤' in sub_text:
            return TC.ON_XYZ_SUMMON
        if '链接召唤' in sub_text or '连接召唤' in sub_text:
            return TC.ON_LINK_SUMMON
        if '仪式召唤' in sub_text:
            return TC.ON_RITUAL_SUMMON
        if '特殊召唤' in sub_text:
            return TC.ON_SPECIAL_SUMMON
        return TC.ON_SUMMON
    if '解放' in sub_text:
        return TC.ON_TRIBUTED
    if '破坏' in sub_text:
        return TC.ON_DESTROYED
    if '送去墓地' in sub_text or '送墓' in sub_text:
        return TC.ON_SENT_TO_GY
    if '除外' in sub_text:
        return TC.ON_BANISHED
    if '从场上离开' in sub_text or '离场' in sub_text:
        return TC.ON_LEAVE_FIELD
    if '反转' in sub_text:
        return TC.ON_FLIP
    if '伤害' in sub_text:
        return TC.ON_DAMAGE_STEP
    if '攻击' in sub_text or '战斗' in sub_text:
        return TC.ON_ATTACK_DECLARED
    return None


def build_alternative_trigger(text: str, card: Optional[Card] = None) -> Optional[AlternativeTrigger]:
    """构建 AlternativeTrigger 结构 (P47 §2.4.3)
    使用规范正则匹配「的场合/成功时/时...或者...的场合/成功时/时」双事件OR模式。
    处理步骤参见§2.4.3提取正则规范。
    """
    if '或者' not in text:
        return None

    # P47-FIX-7: Step 0 — 保护"召唤·特殊召唤"中的"·"不被误解为逻辑运算符
    # 在检测"或者"之前，先保存并恢复此模式
    protected_text = text
    protected_text = protected_text.replace('召唤·特殊召唤', '__SUMMON_OR_SS__')
    protected_text = protected_text.replace('召唤·反转', '__SUMMON_OR_FLIP__')
    protected_text = protected_text.replace('召唤·反转召唤·特殊召唤', '__SUMMON_OR_FLIPSUM_OR_SS__')

    # Step 1-2: 使用规范正则匹配
    alt_pattern = re.compile(
        r'(.+?)(的场合|成功时|时)(或者)(.+?)(的场合|成功时|时)'
    )
    m = alt_pattern.search(protected_text)
    if not m:
        return None

    option_a_raw = m.group(1).strip()
    option_b_raw = m.group(4).strip()
    # 恢复保护占位符
    option_a = option_a_raw.replace('__SUMMON_OR_SS__', '召唤·特殊召唤')
    option_b = option_b_raw.replace('__SUMMON_OR_SS__', '召唤·特殊召唤')
    option_a = option_a.replace('__SUMMON_OR_FLIP__', '召唤·反转')
    option_b = option_b.replace('__SUMMON_OR_FLIP__', '召唤·反转')
    option_a = option_a.replace('__SUMMON_OR_FLIPSUM_OR_SS__', '召唤·反转召唤·特殊召唤')
    option_b = option_b.replace('__SUMMON_OR_FLIPSUM_OR_SS__', '召唤·反转召唤·特殊召唤')

    # Step 3: 对每个子段分别调用trigger_condition判定
    tc_a = _resolve_alt_trigger_condition(option_a, card)
    tc_b = _resolve_alt_trigger_condition(option_b, card)

    # Step 6: 若两个子段匹配到同一枚举 → 不创建AlternativeTrigger，使用trigger_constraint
    if tc_a is not None and tc_b is not None and tc_a == tc_b:
        return None

    # Step 5: 若仅一个子段匹配 → 回退为传统单枚举，记录warning
    if tc_a is None or tc_b is None:
        import warnings
        warnings.warn(f'build_alternative_trigger: only one sub-condition matched for "{text}"')
        return None

    # Step 4: 两个子段均成功匹配到不同的trigger_condition → 创建AlternativeTrigger
    # 从概率表获取各子选项的timing_window
    from probability_tables import TIMING_WINDOW
    tc_a_str = tc_a.name if hasattr(tc_a, 'name') else str(tc_a)
    tc_b_str = tc_b.name if hasattr(tc_b, 'name') else str(tc_b)
    tw_a = TIMING_WINDOW.get(tc_a_str, 0.30)
    tw_b = TIMING_WINDOW.get(tc_b_str, 0.30)

    # 各子选项独立判定spell_speed（框架 §2.4.3）：SPELL/TRAP→SS2，Quick Effect关键词文本→SS2
    # 总spell_speed由下游取max(ss_i)（已实现）——如Option A=SS1、Option B=SS2（含Quick Effect关键词）
    _is_spell_trap = card is not None and card.ctype & (TYPE_TRAP | TYPE_SPELL)
    ss_a = 2 if (_is_spell_trap or is_quick_effect(option_a)) else 1
    ss_b = 2 if (_is_spell_trap or is_quick_effect(option_b)) else 1

    return AlternativeTrigger(
        triggers=[
            TriggerOption(
                trigger_condition=tc_a_str,
                timing_window=tw_a,
                spell_speed=ss_a,
                has_self_constraint='这张卡' in option_a,
            ),
            TriggerOption(
                trigger_condition=tc_b_str,
                timing_window=tw_b,
                spell_speed=ss_b,
                has_self_constraint='这张卡' in option_b,
            ),
        ],
        relation=TriggerRelation.OR
    )


# ===== 效果文本分段辅助 =====
