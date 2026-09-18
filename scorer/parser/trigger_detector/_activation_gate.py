"""_activation_gate — 主动发动闸门检测（'才能发动'/'可以发动' 及宾语插入变体）。"""

import re

# 才能发动 / 才能把…发动（宾语可带位置短语，如"才能把这个效果在墓地发动"）
# 可以发动 / 可以把<自身>发动——不放行"可以把1张手卡送去墓地让那个发动无效"这类代价句
CAN_ACTIVATE_RE = re.compile(
    r'才能(?:把[^。，\n]{0,12})?发动'
    r'|可以发动'
    r'|可以把(?:这张卡的效果|这张卡|这个效果|那张卡|那个效果|此卡|这只怪兽|「[^」]+」)(?:的效果)?发动')


def has_activation_gate(text: str) -> bool:
    """文本含玩家主动发动闸门 → 该段是发动型效果，非持续(PASSIVE)效果。"""
    return bool(CAN_ACTIVATE_RE.search(text))
