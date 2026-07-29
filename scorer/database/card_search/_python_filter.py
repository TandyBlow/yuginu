"""_python_filter — 由 card_search.py 拆出"""


from __future__ import annotations
import re

def _python_filter(
    card: "Card",
    criteria: CardSearchCriteria,
    string_table=None,
) -> bool:
    """在 Python 层对 Card 对象做进一步筛选（SQL 无法完成的过滤）。

    Args:
        card: Card 对象
        criteria: 搜索条件
        string_table: StringTable 实例（用于字段名解析）

    Returns:
        True 表示通过筛选
    """
    # ── 效果文本正则 ──
    if criteria.effect_regex:
        text = card.effect_text + (card.pendulum_effect or "")
        if not re.search(criteria.effect_regex, text):
            return False

    # ── 字段/系列 ──
    if criteria.archetype:
        archetype = criteria.archetype
        found = False
        # 检查 Card 的 archetypes 集合
        for arch in card.archetypes:
            if archetype in arch or arch in archetype:
                found = True
                break
        # 也检查 effect_text 中的「」引用
        if not found and f"「{archetype}」" in card.effect_text:
            found = True
        if not found:
            return False

    # ── 效果文本关键词（如果 SQL 层已经处理，这里可做二次精确过滤） ──
    if criteria.effect_keywords and criteria.effect_keyword_mode.upper() == "AND":
        text = card.effect_text + (card.pendulum_effect or "")
        for kw in criteria.effect_keywords:
            if kw not in text:
                return False

    # ── 种族关键词（SQL 已筛选，这里确保不会因同名字段误匹配） ──
    # （SQL 层面已精确处理，无需额外检查）

    # ── 禁限状态中文映射 ──
    # （SQL 层已处理，无需额外检查）

    return True
