"""_choose_one — ●bullet CHOOSE_ONE 多选一子Effect解析 (从 _segment_group.py 拆出)"""

import re
from typing import List
from model.card import Card, Effect, FrequencyRestriction, TriggerCondition
from parser.trigger_detector import detect_trigger

from .._effect import _parse_single_effect
from ._numbered import _parse_numbered

T = TriggerCondition  # shorthand


def _parse_choose_one(card: Card, text: str, choose_match) -> List[Effect]:
    # §2.6 规则9/P45新增·GAP-1修复: ●bullet CHOOSE_ONE——多选一子Effect
    # 每个●子项视为一个独立子Effect，frequency_restriction强制设为CHOOSE_ONE_PER_TURN
    # ICP聚合时取max(各子项ICP)而非求和
    bullets = re.findall(r'[●\*](.+?)(?=[●\*]|$)', text, re.DOTALL)

    if not bullets:
        return _parse_numbered(card, text)

    preamble_ignition = bool(re.search(r'(?:才能|可以).{0,40}(?:发动|适用|使用)', text))

    # 检查前导文本（●子弹之前的部分）是否有非IGNITION触发条件
    _preamble_text = re.split(r'[●\*]', text)[0].strip()
    _preamble_tc = detect_trigger(_preamble_text, card) if _preamble_text else T.UNKNOWN

    effects = []

    # 使用统一互斥组id标记同属一个CHOOSE_ONE组的子Effect
    # 负值key避免与SHARED_OPT的正值哈希(1..100)碰撞；同段子弹共享同一组ID
    me_group_key = -id(text)
    for i, bt in enumerate(bullets):
        e = _parse_single_effect(card, bt.strip(), i + 1)
        if e:
            if e._trigger_condition == T.UNKNOWN and preamble_ignition:
                e._trigger_condition = T.IGNITION
            elif e._trigger_condition == T.UNKNOWN and _preamble_tc not in (T.UNKNOWN, T.IGNITION):
                e._trigger_condition = _preamble_tc
            # P45强制设置: CHOOSE_ONE子Effect的频率限制（临时槽，末端同步为原子）
            e._freq_decl = FrequencyRestriction.CHOOSE_ONE_PER_TURN
            e._shared_opt_group_id = me_group_key
            effects.append(e)

    return effects
