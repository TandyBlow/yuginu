"""effect_parsing — 由 trigger_detector.py 拆出"""

import re
from typing import Optional, Callable
from dataclasses import dataclass, field
from model.card import (Card, EffectMeta, TriggerCondition as TC, FrequencyRestriction, TimingWord, TargetType, TriggerConstraint, CompoundTrigger, AlternativeTrigger, TriggerOption, TriggerRelation, ScopeCondition)

from ._activation_gate import CAN_ACTIVATE_RE, has_activation_gate


def parse_effect_parts(eff: EffectMeta, text: str):
    """§2.6规则4-10: 效果文本分段边界情况
    
    P45新增·GAP-18修复: cost/effect边界无"才能发动"歧义处理
    - 若文本含"丢弃N张手卡，那之后..."且无"才能发动" → "丢弃"是effect的一部分，不计为cost
    - 判定流程：先检测"才能发动"定位cost/effect边界 → 若无"才能发动" → 整段视为effect
    - 若有"丢弃"+"那之后/再"+"可以"→检测"可以"前的"才能发动"→若无→整段effect
    """
    # 规则4: 发动闸门分割（才能发动 / 才能把X发动 / 可以发动）
    _gate = CAN_ACTIVATE_RE.search(text)
    if _gate:
        _head = text[:_gate.start()]
        eff.condition_text = _head
        eff.effect_text = text[_gate.end():]
        # P??-FIX: 排除尾随时点限制句误切——「这个效果在对方回合才能发动」等句式中
        # 「才能发动」不是cost/effect边界，而是整个效果的发动时点限制。
        # 特征：effect_text为空或仅剩标点（句号/逗号），说明真实效果在split前已描述完毕。
        # 此时回退到全文作为effect_text，condition_text留空。
        # P??-FIX: 排除「才能发动和处理/和适用」等连动式误切——「和」连接「发动」与「处理/适用」
        # 共同受「才能」管辖，不是cost/effect边界。如「宝玉的引导」中「这个效果在…存在的场合才能发动和处理」。
        _eff_stripped = eff.effect_text.strip()
        if (not _eff_stripped
            or _eff_stripped in ('。', '.', '，', ',', '；', ';')
            or re.match(r'^(?:以及|及|和|并)\s*(?:处理|适用|发动)[。，]?$', _eff_stripped)):
            eff.effect_text = text
            eff.condition_text = ''
        else:
            # P??-FIX: Strip leading punctuation from effect_text after "才能发动" split
            # e.g. "才能发动。场上最多3张卡回到手卡" → effect_text becomes "场上最多3张卡回到手卡"
            eff.effect_text = re.sub(r'^[。，、；：.．,;:\s]+', '', eff.effect_text)
        if '把' in _head and re.search(r'(?:送去墓地|解放|除外|丢弃|回到手卡|取除)', _head):
            eff.cost_text = _head
        if '那之后' in eff.effect_text and '可以' in eff.effect_text:
            # §2.6规则5a/规则10: "那之后，可以"——后段可选效果拆分
            parts = re.split(r'那之后[,，]可以', eff.effect_text, maxsplit=1)
            if len(parts) == 2:
                eff.effect_text = parts[0].strip()
                eff.optional_effect_text = parts[1].strip()
    # 规则6: '的场合，'/'的场合发动'分割（无才能发动时）
    # 现代文本格式：'的场合发动。'（无逗号模式，如翻转效果/旧卡）
    # P??-FIX: 当文本以"只要"开头（持续/永续效果）时跳过分割，
    # 因为"的场合"在永续效果中是条件性修正子句，不是发动条件/效果边界
    elif not re.sub(r'^[①-⑳][：:]', '', text).startswith('只要') and (m := re.match(r'(.+?)的(?:场合|时)(?:[，,]\s*|\s*发动[。.]?\s*)([\s\S]+)', text)):
        # P??-FIX: 仅当'的场合/时'前无句号时分割——有句号意味着该条件是子效果条件，
        # 而非整个效果的发动条件（如装备卡连续描述：A。B。这个效果成功的场合，C。）
        if '。' not in m.group(1):
            eff.condition_text = m.group(1)
            eff.effect_text = m.group(2)
        else:
            eff.effect_text = text
    # 规则6.5: 「当...时/的场合」场域条件分割（旧卡中文翻译无「的」前缀）
    # 例：「当自己场上存在3只表侧表示的「三峰驼」时，祭掉其中2只，就可以抽3张卡。」
    # 旧卡无「才能发动」，使用「当...时」引导条件状语；
    # 「当...时」中的「时」是条件状语的组成部分而非事件触发时机。
    # 仅在未被规则4/6捕获时做此回退分割。仅在文本含动作关键词时触发
    # （排除仅含永续数值变化的PASSIVE效果）。
    elif re.search(r'当[^。，\n]{0,80}(?:存在|有)[^。，\n]{0,30}(?:时|的场合)', text) \
         and re.search(r'(?:祭|解放|抽|特殊召唤|加入|破坏|除外|丢弃|送去|支付)', text):
        _dang_m = re.search(r'当[^。，\n]{0,80}(?:存在|有)[^。，\n]{0,30}(?:时|的场合)', text)
        _end = _dang_m.end()
        if _end < len(text) and text[_end:_end+1] in ('，', ','):
            _end += 1
        eff.condition_text = text[:_dang_m.end()]
        eff.effect_text = text[_end:].strip()
    # 规则7: 孤立发动——文本含"发动"但无"才能"前导，
    # 且"发动"前存在cost动词（如"解放发动""送去墓地发动""支付基本分发动"等）。
    # 旧卡常用「解放发动」而非现代PSCT的「解放才能发动」。
    # 将cost动词之前的部分作为condition/cost文本，其后作为效果文本。
    elif m := re.search(r'(?:解放|作为祭品|送去墓地|除外|丢弃|支付)[^。，\n]{0,40}?发动', text):
        # 定位"发动"的起始位置（2个CJK字符，len=2）
        split_at = m.end() - 2
        eff.condition_text = text[:split_at]
        eff.effect_text = text[m.end():].lstrip('。，、：;. ')
        # 若condition含"把"及cost动词，标记为cost_text
        if '把' in eff.condition_text and re.search(r'(?:送去墓地|解放|除外|丢弃|回到手卡|取除)', eff.condition_text):
            eff.cost_text = eff.condition_text
    else:
        eff.effect_text = text
    # P45新增·GAP-18修复: 无"才能发动"且含"丢弃"+"那之后/再"+"可以" → 整段视为effect
    if not has_activation_gate(text) and '丢弃' in text and ('那之后' in text or '再' in text) and '可以' in text:
        # 检查"可以"之前是否有"才能发动"
        can_pos = text.find('可以')
        pre_can = text[:can_pos] if can_pos >= 0 else ''
        if not has_activation_gate(pre_can):
            # 确认无cost边界 → 整段视为effect，使用特殊标记指示不计cost
            eff.cost_text = 'GAP18_NO_COST'  # 特殊标记：明确无cost
