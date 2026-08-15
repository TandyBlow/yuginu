"""parse_apply — 由 legacy_parser.py 拆出"""

import re
from model.card import Card, EffectMeta, TriggerCondition, CostAtom

from .cost_detect import COST_VERB_PATTERNS, detect_legacy_cost_need

def legacy_parse_cost_effect(effect_text: str) -> tuple[str, str, list[CostAtom]]:
    costs: list[CostAtom] = []
    sentences = re.split(r'[。，]', effect_text)
    cost_text_parts = []
    effect_text_parts = []
    found_cost = False
    for sent in sentences:
        sent = sent.strip()
        if not sent:
            continue
        is_cost = False
        for pattern, cost_type, base_cost in COST_VERB_PATTERNS:
            m = re.search(pattern, sent)
            if m:
                # P??-FIX: 对方支付保护——"对方/对手支付XX基本分"是效果(LP伤害)，非cost
                if '支付' in m.group() and '基本分' in m.group():
                    _before_start = max(0, m.start() - 20)
                    _before = sent[_before_start:m.start()]
                    if re.search(r'(?:对方|对手)\s*$', _before):
                        break  # matched but not cost — skip to next sentence
                    # P??-FIX: 攻击宣言后文保护——"若不支付...则不能攻击宣言"中的LP支付不计为cost
                    _after = sent[m.end():m.end() + 60]
                    if re.search(r'(?:攻击宣言|不能攻击)', _after):
                        break
                # P87-FIX: 特殊召唤条件保护——含"才能特殊召唤"的句子是召唤规则，非cost
                # 如："把自己墓地存在的岩石族怪兽除外才能特殊召唤"中的"除外"不是cost。
                if re.search(r'才能特殊召唤', sent[m.end():m.end()+60]):
                    break
                # P??-FIX: LP减半语境保护——COST_SELF_LP_HALF出现在非首句时是效果而非cost
                # 如"②：自己结束阶段发动。自己基本分变成一半。"中后半句是效果内容。
                if cost_type == 'COST_SELF_LP_HALF' and effect_text_parts:
                    break  # not cost — previous sentence already classified as effect
                qty = 1
                if m.lastindex and m.lastindex >= 1:
                    try:
                        qty = int(m.group(1))
                    except (ValueError, IndexError):
                        qty = 1
                costs.append(CostAtom(type=cost_type, quantity=qty))
                is_cost = True
                break
        if is_cost:
            cost_text_parts.append(sent)
            found_cost = True
        elif not found_cost or re.search(r'(?:发动|使用|适用|效果|伤害|破坏|特殊召唤|加入手卡|抽卡|回到|变成|攻击|表示|无效|选择|放置|加入|得到|解放|送去|进行|确认|放回|回复|基本分)', sent):
            effect_text_parts.append(sent)
    cost_text = '。'.join(cost_text_parts)
    remaining_effect = '。'.join(effect_text_parts)
    return cost_text, remaining_effect, costs


def legacy_is_mandatory(trigger_condition: TriggerCondition, text: str) -> bool:
    has_optional = ('可以' in text) or ('才能发动' in text)  # 补设计2026-08-15：与 is_mandatory 对齐，OCG"才能发动"=选发
    if has_optional:
        return False
    if trigger_condition in (
        TriggerCondition.IGNITION, TriggerCondition.IGNITION_FROM_HAND,
        TriggerCondition.IGNITION_FROM_PENDULUM_ZONE,
        TriggerCondition.CONDITIONAL_IGNITION_FROM_HAND,
        TriggerCondition.CONDITIONAL_IGNITION_FROM_GY,
        TriggerCondition.CONDITIONAL_IGNITION_FROM_HAND_GY,
        TriggerCondition.CONDITIONAL_IGNITION_FROM_BANISH,
        TriggerCondition.UNKNOWN,
    ):
        return False
    return True


def apply_legacy_fallback(effect: EffectMeta, card, full_text: str = "") -> bool:
    """对Effect应用旧卡回退解析。返回True表示已应用。

    P66-FIX: 当常规cost提取器已成功提取cost时，不再覆盖effect_text。
    旧卡回退解析中句子级别的cost切分对PSCT时代卡片过于激进，
    会误将效果内容（如「把那1只怪兽的等级上升1星」）剥离出effect_text，
    因为同一句中出现了cost动词（如「支付500基本分」）。
    这导致LEVEL_CHANGE等原子丢失，ICP被低估为0。
    现在仅在常规提取器未找到cost时进行完整覆盖，
    否则仅补充常规提取器遗漏的cost类型。
    """
    if not detect_legacy_cost_need(effect.effect_text, effect.cost_text, full_text):
        return False
    cost_text, effect_text, costs = legacy_parse_cost_effect(effect.effect_text)
    if costs and effect_text.strip():
        effect.cost_text = cost_text
        # 始终更新effect_text为剥离cost后的部分：
        # 当parse_effect_parts未做分割（无"才能发动"）时，
        # effect_text仍包含cost动词，会导致atom_extractor错误提取
        # 为正面去除原子（如从"除外"误提取BANISH而非ATK_GAIN）。
        effect.effect_text = effect_text
        if not effect.costs:
            effect.costs = costs
            effect.is_mandatory = legacy_is_mandatory(effect._trigger_condition, effect.effect_text)
        else:
            # 补充可能遗漏的cost类型
            existing_types = {c.type for c in effect.costs}
            for lc in costs:
                if lc.type not in existing_types:
                    effect.costs.append(lc)
    return True
