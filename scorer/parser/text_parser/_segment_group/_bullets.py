"""_bullets — 普通●bullet解析（非阈值、非CHOOSE_ONE） (从 _segment_group.py 拆出)"""

import re
from typing import List
from model.card import Card, EffectMeta, TriggerCondition
from parser.trigger_detector import detect_trigger

from .._effect import _parse_single_effect
from ._numbered import _parse_numbered
from ._threshold_bullets import _try_parse_threshold_bullets

T = TriggerCondition  # shorthand


def _parse_bullets(card: Card, text: str) -> List[EffectMeta]:
    # §2.6 规则7/P20修复·新增: 检测●阈值分支——"●N张以上：效果"
    # 解析为 ConditionalAtomGroup 列表，存入单个 EffectMeta.conditional_groups
    # P??-FIX: 扩展匹配 ●N张以下: 和 ●N至M张: 模式

    # 先尝试阈值分支解析
    threshold_result = _try_parse_threshold_bullets(card, text)
    if threshold_result is not None:
        return threshold_result

    # 普通●bullet（无阈值）
    bullets = re.findall(r'[●\*](.+?)(?=[●\*]|$)', text, re.DOTALL)

    if not bullets:
        return _parse_numbered(card, text)

    # P??-FIX: 描述性子弹检测——当子弹仅为条件/类型说明（非独立效果）时，
    # 合并整个文本为一个效果，避免因子弹被拆分为独立效果而丢失前文效果原子。
    # 如「星宵龙转（6278008）」的子弹只是对特殊召唤条件的类型说明，
    # 而实际效果动作（特殊召唤、回额外卡组）均在前文中。
    _preamble_text2 = re.split(r'[●\*]', text)[0].strip()

    # P??-FIX: 条件描述性子弹检测——当前导文本含"以下条件"时，
    # 子弹为条件说明而非独立效果（如"娱乐决斗（19162134）"的条件型效果）
    # 合并整个文本为一个效果
    if re.search(r'以下条件', _preamble_text2):
        _e = _parse_single_effect(card, text, 1)
        if _e:
            if _e._trigger_condition == T.UNKNOWN:
                _e._trigger_condition = T.IGNITION
            return [_e]

    # P??-FIX: 选择列表描述性子弹检测——当前导文本含"选以下的"时，
    # 子弹为选择列表项而非独立效果（如"七皇升格(23153227)"的选择列表）
    # 合并整个文本为一个效果
    if re.search(r'选以下的', _preamble_text2):
        _e = _parse_single_effect(card, text, 1)
        if _e:
            if _e._trigger_condition == T.UNKNOWN:
                _e._trigger_condition = T.IGNITION
            return [_e]

    # P??-FIX: 条件分支描述性子弹检测——当主效果前导文本含"以下效果适用"时，
    # 子弹为条件分支描述而非独立效果（如"洗脑解放"的持有者分支效果）。
    # 类似"以下条件"和"选以下的"，合并整个文本为一个效果，使原子提取器
    # 能看到完整上下文（如前导句中的"对方"关键词用于TAKE_CONTROL判定）。
    if re.search(r'以下效果(?:各自)?适用|以下效果的适用', _preamble_text2):
        _e = _parse_single_effect(card, text, 1)
        if _e:
            if _e._trigger_condition == T.UNKNOWN:
                _e._trigger_condition = T.IGNITION
            return [_e]

    _has_activation = bool(re.search(r'才能发动|可以发动', _preamble_text2))

    # APF-FIX: 子弹描述性检测不再仅限 _has_activation——前导句为
    # 「以下效果各适用」等非发动句式时也应合并描述性子弹为一个效果。
    # 解决卡61822419「拥抱过咎的魔瞳」：3个●为效果说明而非独立效果。
    _any_independent = False
    for _bt in bullets:
        _bt_s = _bt.strip()
        # 独立效果子弹包含动作动词或来源标记
        if (re.search(r'(?:从卡组|从手卡|从墓地|从除外|从场上|从额外)', _bt_s)
            or re.search(r'(?:特殊召唤|加入手卡|抽卡|破坏|除外|无效化?|给与|回复|放置|盖放|通常召唤)', _bt_s)
            or re.search(r'把[^。，]*?(?:破坏|除外|无效|特殊召唤|加入|送去|回到|返回|放置|盖放)', _bt_s)
            or re.search(r'(?:作为代替|替代|当作|视为|上升|下降)', _bt_s)
            or re.search(r'可以将?[^。，]*?(?:特殊召唤|加入|破坏|除外)', _bt_s)
            or re.search(r'才能发动|可以发动|可以选择|可以适用', _bt_s)):
            _any_independent = True
            break
    if not _any_independent:
        # 所有子弹均为描述性——将整体文本作为一个效果处理
        _e = _parse_single_effect(card, text, 1)
        if _e:
            if _e._trigger_condition == T.UNKNOWN:
                _e._trigger_condition = T.IGNITION
            return [_e]

    preamble_ignition = bool(re.search(r'(?:才能|可以).{0,40}(?:发动|适用|使用)', text))
    # P62-FIX: Coin-toss/dice-roll outcome bullets — bullets like "\d+次(?:都是)?[表里]的场合"
    # are conditional outcomes of a single IGNITION activation, not independent trigger conditions.
    # Check if the preamble describes a coin-toss/dice-roll action, or if any bullet
    # matches a coin-flip outcome condition pattern.
    if not preamble_ignition:
        if re.search(r'(?:进行|掷|投掷|抛|猜).{0,10}硬币|掷骰子|骰子', text) or \
           re.search(r'\d+次(?:都是)?[表里]的场合', text):
            preamble_ignition = True

    # 检测前导段（首个●前的文本）的触发条件，用于子弹继承
    # 典型场景："这张卡在主要阶段反转的场合发动。以下效果各适用。" → ON_FLIP
    _preamble_tc = detect_trigger(_preamble_text2, card) if _preamble_text2 else T.UNKNOWN

    effects = []

    for i, bt in enumerate(bullets):
        e = _parse_single_effect(card, bt.strip(), i + 1)
        if e:
            # 子弹继承前导段的触发条件
            # 1) IGNITION优先：前导段含"才能发动/可以发动"且子弹UNKNOWN→IGNITION
            if e._trigger_condition == T.UNKNOWN and preamble_ignition:
                e._trigger_condition = T.IGNITION
            # 2) 非IGNITION触发继承：前导段有明确触发条件时覆盖所有子弹
            #    （子弹文本可能含"对方场上...特殊召唤"等导致误检测的效果动作描述词）
            elif _preamble_tc is not None and _preamble_tc not in (T.UNKNOWN, T.IGNITION):
                e._trigger_condition = _preamble_tc
            effects.append(e)

    # P??-FIX: 当bullet前导段含"得到以下效果"时，bullet是授予(rider)效果而非卡片自身效果。
    # 授予效果的成本由被授予的怪兽承担，从卡片ICP中清除以避免双重扣分。
    # 典型卡例：8778267「渗透融合」— ①融合召唤 + ●授予效果
    if re.search(r'得到以下效果|获得以下效果', _preamble_text2):
        for _e in effects:
            _e.costs = []

    # P??-FIX: 当bullet前导段含编号效果标记(①-⑳)且含发动关键词(才能发动/可以发动)时，
    # 前导段本身是独立效果（如「①：条件才能发动。[动作]」），不应因bullet独立而丢失。
    # 典型卡例：8778267「渗透融合」— ①融合召唤 + ●授予效果
    _pre_has_numbered = bool(re.match(r'[①-⑳][：:]', _preamble_text2))
    _pre_has_activation = bool(re.search(r'才能发动|可以发动', _preamble_text2))
    if _pre_has_numbered and _pre_has_activation:
        _pre_eff = _parse_single_effect(card, _preamble_text2, 0)
        if _pre_eff and _pre_eff.atoms:
            for _idx, _e in enumerate(effects):
                _e.id = _idx + 2
            _pre_eff.id = 1
            effects.insert(0, _pre_eff)

    return effects
