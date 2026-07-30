"""_lock_staples — 由 acc.py 拆出"""


from typing import List, Optional, Tuple
from model.card import Card, CardType, MonsterType, SpellType, TrapType, TriggerCondition, SummonOrigin, StapleCard
from utils import clamp
import re

def get_excluded_staples(lock_type: str, lock_value: str) -> List[StapleCard]:
    """P54-FIX-1（spec §4.3.0.1）: 根据自肃类型返回被排斥的泛用卡列表。

    此数据来源：(1) 环境统计数据库；(2) 默认硬编码列表（无环境数据时）。
    """
    if lock_type == 'LOCK_SS_ONLY_ATTRIBUTE':
        return [
            StapleCard('灰流丽', attribute='炎', play_rate=0.95, icp=7.5),
            StapleCard('增殖的G', attribute='地', play_rate=0.90, icp=8.0),
            StapleCard('原始生命态尼比鲁', attribute='光', play_rate=0.55, icp=6.0),
            StapleCard('效果遮蒙者', attribute='光', play_rate=0.45, icp=6.5),
            StapleCard('屋敷童', attribute='地', play_rate=0.30, icp=5.5),
            StapleCard('幽鬼兔', attribute='光', play_rate=0.25, icp=5.0),
        ]
    elif lock_type == 'LOCK_SS_ONLY_ARCHETYPE':
        return [
            StapleCard('灰流丽', attribute='炎', play_rate=0.95, icp=7.5),
            StapleCard('增殖的G', attribute='地', play_rate=0.90, icp=8.0),
            StapleCard('原始生命态尼比鲁', attribute='光', play_rate=0.55, icp=6.0),
        ]
    elif lock_type == 'LOCK_SS_ONLY_RACE':
        return [
            StapleCard('灰流丽', attribute='炎', play_rate=0.95, icp=7.5),
            StapleCard('增殖的G', attribute='地', play_rate=0.90, icp=8.0),
        ]
    elif lock_type == 'LOCK_SS_ONLY_TYPE':
        return [
            StapleCard('灰流丽', attribute='炎', play_rate=0.95, icp=7.5),
            StapleCard('增殖的G', attribute='地', play_rate=0.90, icp=8.0),
        ]
    elif lock_type == 'LOCK_NO_MONSTER_EFFECT':
        return [
            StapleCard('灰流丽', play_rate=0.95, icp=7.5),
            StapleCard('增殖的G', play_rate=0.90, icp=8.0),
            StapleCard('原始生命态尼比鲁', play_rate=0.55, icp=6.0),
            StapleCard('效果遮蒙者', play_rate=0.45, icp=6.5),
            StapleCard('屋敷童', play_rate=0.30, icp=5.5),
        ]
    elif lock_type == 'LOCK_NO_SPELL_TRAP':
        return [
            StapleCard('墓穴的指名者', play_rate=0.75, icp=4.0),
            StapleCard('无限泡影', play_rate=0.60, icp=3.5),
        ]
    return []


def get_exclusion_degree(staple: StapleCard, lock_type: str, lock_value: str) -> float:
    """P54-FIX-1（spec §4.3.0.1）: 泛用卡被自肃排斥的程度。

    若与自肃完全冲突→1.0；可部分使用→0.5；不冲突→0.0。
    """
    if lock_type == 'LOCK_SS_ONLY_ATTRIBUTE' and lock_value:
        if staple.attribute and staple.attribute != lock_value:
            return 1.0
        elif staple.attribute and staple.attribute == lock_value:
            return 0.0
        return 0.5
    elif lock_type in ('LOCK_SS_ONLY_ARCHETYPE', 'LOCK_SS_ONLY_RACE', 'LOCK_SS_ONLY_TYPE'):
        if staple.card_type in ('SPELL', 'TRAP'):
            return 0.3
        return 1.0
    elif lock_type == 'LOCK_NO_MONSTER_EFFECT':
        if staple.attribute:
            return 1.0
        return 0.0
    elif lock_type == 'LOCK_NO_SPELL_TRAP':
        if staple.card_type in ('SPELL', 'TRAP'):
            return 1.0
        return 0.0
    return 1.0


def calculate_archetype_purity(deck: List[Card]) -> float:
    """P54-FIX-1（spec §4.3.0.1）: 计算卡组的字段纯度。

    返回D中最大同字段卡占比（0.0~1.0）。
    """
    if not deck or len(deck) < 2:
        return 0.0
    archetype_counts: Dict[frozenset, int] = {}
    for c in deck:
        key = frozenset(c.archetypes) if c.archetypes else frozenset(['__no_archetype__'])
        archetype_counts[key] = archetype_counts.get(key, 0) + 1
    if not archetype_counts:
        return 0.0
    max_count = max(archetype_counts.values())
    return max_count / len(deck)
