"""parse — 由 lock_extractor.py 拆出"""

import re
from typing import Optional
from model.card import Lock

def _parse_duration(text: str) -> str:
    """§4.3: 从自肃文本提取持续时间（duration）

    返回 TURN_END / THIS_TURN / WHILE_ON_FIELD / DUEL
    """
    if re.search(r'直到回合结束时|直到结束阶段', text):
        return "TURN_END"
    if re.search(r'决斗中', text):
        return "DUEL"
    if re.search(r'只要这张卡在场上[存表]|表侧表示存在期间', text):
        return "WHILE_ON_FIELD"
    if re.search(r'这个回合', text):
        return "THIS_TURN"
    return "THIS_TURN"  # 默认


def _parse_timing(text: str) -> str:
    """§4.3: 从自肃文本提取时间窗口（timing）

    返回 POST_ACTIVATION / TURN_LOCK / IMMEDIATE

    提取规则（§4.3 / P18修复）：
    - "这个效果的发动后" → POST_ACTIVATION（发动后开始生效，可在发动前先做其他操作）
    - "发动的回合" / "这个回合" → TURN_LOCK（全局回合锁定，无顺序灵活性）
    - "直到回合结束时" / "直到结束阶段"（且无"发动后"）→ TURN_LOCK（回合约束）
    - 其余 → IMMEDIATE（立即生效）
    """
    if re.search(r'这个效果的发动后', text):
        return "POST_ACTIVATION"
    if re.search(r'发动的回合', text):
        return "TURN_LOCK"
    if re.search(r'这个回合', text):
        return "TURN_LOCK"
    # P18: "仅含'直到回合结束时'且无'发动后'→ timing=TURN_LOCK"
    if re.search(r'直到回合结束时|直到结束阶段', text):
        return "TURN_LOCK"
    return "IMMEDIATE"  # 默认


def _parse_duration_and_timing(text: str) -> tuple[str, str]:
    """§4.3 / P18修复: 联合提取 duration + timing
    
    POST_ACTIVATION + THIS_TURN 持续时间歧义消解：
    - 同时含"这个效果的发动后"和"直到回合结束时"→ timing=POST_ACTIVATION, duration=TURN_END
    - 仅含"这个效果的发动后"且无"直到"→ timing=POST_ACTIVATION, duration=THIS_TURN（默认）
    - 仅含"直到回合结束时"且无"发动后"→ timing=TURN_LOCK, duration=TURN_END
    """
    dur = _parse_duration(text)
    timing = _parse_timing(text)
    return dur, timing
