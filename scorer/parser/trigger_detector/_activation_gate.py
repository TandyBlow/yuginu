"""_activation_gate — 主动发动闸门检测（'才能发动' 及其插入宾语变体）。"""

import re

# 才能发动 / 才能把这张卡·这个效果·那张卡发动（宾语插入）
CAN_ACTIVATE_RE = re.compile(r'才能(?:把[^。，\n]{0,12})?发动')


def has_activation_gate(text: str) -> bool:
    """文本含玩家主动发动闸门 → 该段是发动型效果，非持续(PASSIVE)效果。"""
    return bool(CAN_ACTIVATE_RE.search(text))
