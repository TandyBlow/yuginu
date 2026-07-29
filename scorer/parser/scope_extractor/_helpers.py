"""_helpers — 由 scope_extractor.py 拆出"""


import re
from model.card import ScopeCondition
from ._patterns import _QUANTITY_PREFIX_CHARS

def _detect_negation_in_context(text: str, match_end: int) -> bool:
    """检测 RACE/ATTRIBUTE 匹配位置附近是否有"以外/之外"否定修饰。

    典型模式：
    - "念动力族以外的" → 排除念动力族 → NEQ
    - "光属性以外的"  → 排除光属性 → NEQ
    - "天使族以外的场上" → 排除天使族 → NEQ

    检测范围：匹配结束位置前后 8 字符内出现"以外/之外"。
    """
    window_start = max(0, match_end - 2)
    window_end = min(len(text), match_end + 8)
    window = text[window_start:window_end]
    return bool(re.search(r'以外|之外', window))


# 量词/单位前缀——RACE_PATTERNS 的 `([一-鿿]+)族` 贪婪匹配
# 会把"1只念动力族"里的"只"吃进 RACE 名（→ "只念动力"）。提取后需剥离。


def _strip_quantity_prefix(value: str) -> str:
    """剥离 RACE/ATTRIBUTE value 前的量词字符（如"只念动力"→"念动力"）。"""
    v = value
    while v and v[0] in _QUANTITY_PREFIX_CHARS:
        v = v[1:]
    return v


def _build_race_or_attr(scope_type: str, raw_value: str, text: str, match_end: int) -> ScopeCondition:
    """构造 RACE/ATTRIBUTE ScopeCondition：剥离量词前缀 + 检测以外否定。"""
    value = _strip_quantity_prefix(raw_value)
    op = "NEQ" if _detect_negation_in_context(text, match_end) else "EQ"
    return ScopeCondition(scope_type=scope_type, value=value, operator=op)


# ScopeGroup 对应 spec §3.1 的 ScopeGroup 类，定义于 model/card.py
