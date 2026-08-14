"""isd_extensions.tribute_helpers — 由 split_isd_extensions.py 从 isd_extensions.py 逐字切出。"""

from database.card_db import TYPE_MONSTER, TYPE_SPIRIT
from utils import clamp
from model.card import Card, Effect, TriggerCondition, AtomEffect, TargetOwner
import re

def calculate_tribute_feasibility(required_level: int, deck: list[Card]) -> float:
    """
    计算解放素材凑齐等级的可行性 (spec §4.1.1 tribute_accessibility 内部算法):
    扫描D中能提供祭品的怪兽，按等级从高到低排序，
    凑齐合计等级 ≥ required_level 所需的最小怪兽数。
    返回 [0.0, 1.0]，值越大表示越容易凑齐。
    """
    qualifying_monsters = [
        m for m in deck
        if m.clevel is not None and m.clevel >= 1
    ]
    if not qualifying_monsters:
        return 0.0

    sorted_by_level = sorted(qualifying_monsters, key=lambda m: m.clevel, reverse=True)
    accumulated = 0
    count = 0
    for m in sorted_by_level:
        accumulated += m.clevel
        count += 1
        if accumulated >= required_level:
            break

    if accumulated < required_level:
        return 0.0  # 全部怪兽凑齐也不够等级

    # 3只以下解放=容易，否则=困难
    tribute_feasibility = 1.0 if count <= 3 else 0.6
    # 密度因子：可用怪兽越多越好
    density_factor = min(1.0, len(qualifying_monsters) / 10.0)
    return tribute_feasibility * density_factor


def extract_banish_alternative_condition(ritual_text: str) -> str:
    """从仪式魔法文本中提取墓地除外替代解放的约束条件。
    如 "把自己墓地的灵魂怪兽除外" → "灵魂怪兽"
    如 "把自己墓地的1只怪兽除外" → "1只怪兽"
    """
    import re
    # Spec §4.1.1 提取正则: 作为(?:解放|祭品)的代替而?把(?:自己墓地|自己·对方墓地).{0,20}除外
    # 捕获中间的约束条件（如"灵魂怪兽"、"1只怪兽"）
    # 使用 (?<=...) lookbehind 精准定位约束开始位置
    m = re.search(
        r'作为(?:解放|祭品)的代替而?把(?:自己墓地|自己·对方墓地)的?(.{1,20})除外',
        ritual_text
    )
    if m:
        return m.group(1)
    # 回退：提取「」内的内容
    m = re.search(r'「([^」]+)」', ritual_text)
    if m:
        return m.group(1)
    # 回退：提取 '怪兽' 前面的修饰语
    m = re.search(r'把自己墓地的(.{1,20}怪兽)除外', ritual_text)
    if m:
        return m.group(1)
    return ''


def count_qualifying_monsters_in_GY(deck: list[Card], banish_scope: str) -> int:
    """统计 D 中能满足墓地除外条件的怪兽数量。
    banish_scope 如 '灵魂怪兽' 表示需要具有 SPIRIT 特性的怪兽。
    """
    if not banish_scope:
        return 0
    scope_lower = banish_scope.lower()
    count = 0
    for m in deck:
        if not (m.ctype & TYPE_MONSTER):
            continue
        if bool(m.ctype & TYPE_SPIRIT):
            if '灵魂' in scope_lower or 'spirit' in scope_lower:
                count += 1
                continue
        # 通用匹配：怪兽的字段/种族/属性匹配约束
        if scope_lower in str(m.carchetypes).lower():
            count += 1
        elif m.crace and any(scope_lower in r.lower() for r in m.crace):
            count += 1
    return count
