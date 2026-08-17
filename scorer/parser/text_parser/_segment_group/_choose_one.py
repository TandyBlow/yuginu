"""_choose_one — ●bullet CHOOSE_ONE 多选一子Effect解析 (从 _segment_group.py 拆出)"""

import re
from typing import List
from model.card import Card, EffectMeta, FrequencyRestriction, TriggerCondition
from parser.trigger_detector import detect_trigger

from .._effect import _parse_single_effect
from ._numbered import _parse_numbered

T = TriggerCondition  # shorthand


def _parse_choose_one(card: Card, text: str, choose_match) -> List[EffectMeta]:
    # §2.6 规则9/P45新增·GAP-1修复: ●bullet CHOOSE_ONE——多选一子Effect
    # 每个●子项视为一个独立子Effect；默认 frequency=CHOOSE_ONE_PER_TURN 进互斥组聚合
    # 2026-08-12: "各能选择1次"变体（选项不互斥、每个1回合1次）→ 拆为独立效果（不进互斥组）
    bullets = re.findall(r'[●\*](.+?)(?=[●\*]|$)', text, re.DOTALL)

    if not bullets:
        return _parse_numbered(card, text)

    preamble_ignition = bool(re.search(r'(?:才能|可以).{0,40}(?:发动|适用|使用)', text))

    # 检查前导文本（●子弹之前的部分）是否有非IGNITION触发条件
    _preamble_text = re.split(r'[●\*]', text)[0].strip()
    _preamble_tc = detect_trigger(_preamble_text, card) if _preamble_text else T.UNKNOWN

    # 2026-08-12: "各能选择1次"——选项不互斥（每个1回合1次），拆成独立效果而非互斥组。
    # 只匹配"…的以下效果1回合各能选择1次"（bullet语境），不匹配"①②的效果各能使用1次"（编号声明语境）
    each_once = bool(re.search(r'的?以下效果1回合各能(?:选择|适用|发动|使用)1次', text))

    effects = []

    # P??-FIX: choose 段公共前置 reveal 成本（"把那属性的手卡怪兽给对方观看发动"）
    # 位于 ●bullet 之前，_parse_single_effect 看不到 → 对整段 text（含 ●属性 标记）提取
    from parser.cost_extractor import extract_costs
    _reveal_costs = [c for c in extract_costs(text) if c.type == 'COST_REVEAL_WITH_ATTRIBUTE']

    # 使用统一互斥组id标记同属一个CHOOSE_ONE组的子Effect
    # 负值key避免与SHARED_OPT的正值哈希(1..100)碰撞；同段子弹共享同一组ID
    me_group_key = -id(text)
    for i, bt in enumerate(bullets):
        e = _parse_single_effect(card, bt.strip(), i + 1)
        if e:
            if _reveal_costs:
                e.costs = _reveal_costs + (list(e.costs) if e.costs else [])
            if e._trigger_condition == T.UNKNOWN and preamble_ignition:
                e._trigger_condition = T.IGNITION
            elif e._trigger_condition == T.UNKNOWN and _preamble_tc not in (T.UNKNOWN, T.IGNITION):
                e._trigger_condition = _preamble_tc
            if each_once:
                # 独立效果：各能1次 → HARD_OPT_PER_EFFECT(×1.0)，不进互斥组（正常求和）
                e._freq_decl = FrequencyRestriction.HARD_OPT_PER_EFFECT
            else:
                # P45默认: CHOOSE_ONE子Effect进互斥组
                e._freq_decl = FrequencyRestriction.CHOOSE_ONE_PER_TURN
                e._shared_opt_group_id = me_group_key
            effects.append(e)

    return effects
