"""_cond_util — 由 acc.py 拆出"""


from typing import List, Optional, Tuple
from model.card import Card, CardType, MonsterType, SpellType, TrapType, TriggerCondition, SummonOrigin, StapleCard
from utils import clamp
import re

def _count_cards_by_type(deck: List[Card], types: set) -> int:
    """统计D中指定卡片类型的卡数量（内部辅助函数）"""
    count = 0
    for c in deck:
        if c.card_type.name == 'SPELL' and hasattr(c, 'spell_type') and c.spell_type:
            if c.spell_type.name in types:
                count += 1
        elif c.card_type.name == 'TRAP' and hasattr(c, 'trap_type') and c.trap_type:
            if c.trap_type.name in types:
                count += 1
    return count


def _estimate_scope_density_in_D(scope_constraints: list, deck: List[Card]) -> float:
    """估算scope约束在D中的匹配密度（内部辅助函数）"""
    if not scope_constraints or not deck:
        return 1.0
    matches = 0
    for other in deck:
        for sc in scope_constraints:
            st = getattr(sc, 'scope_type', '')
            sv = getattr(sc, 'value', '')
            if st == 'ARCHETYPE' and sv in other.archetypes:
                matches += 1
                break
            elif st == 'CARD_TYPE':
                if sv == 'MONSTER' and other.card_type.name == 'MONSTER':
                    matches += 1
                    break
                elif sv in ('CONTINUOUS_SPELL', 'CONTINUOUS_ST', 'SPELL') and other.card_type.name == 'SPELL':
                    matches += 1
                    break
                elif sv in ('CONTINUOUS_TRAP', 'TRAP') and other.card_type.name == 'TRAP':
                    matches += 1
                    break
            elif st == 'RACE' and sv == other.race:
                matches += 1
                break
            elif st == 'LEVEL_EXACT' and sv == str(getattr(other, 'level', 0) or 0):
                matches += 1
                break
    return matches / max(len(deck), 1)


def matches_card_type_str(c: Card, card_type_str: str) -> bool:
    """检查卡片c是否匹配card_type_str描述"""
    ct = c.card_type
    if card_type_str in ('魔法', 'SPELL', '魔法卡'):
        return ct.name == 'SPELL'
    elif card_type_str in ('陷阱', 'TRAP', '陷阱卡'):
        return ct.name == 'TRAP'
    elif card_type_str in ('怪兽', 'MONSTER', '怪兽卡'):
        return ct.name == 'MONSTER'
    elif card_type_str in ('魔法·陷阱', '魔法·陷阱卡', '魔法或陷阱卡'):
        return ct.name in ('SPELL', 'TRAP')
    elif card_type_str in ('仪式魔法', '仪式魔法卡', 'RITUAL'):
        return ct.name == 'SPELL' and getattr(c, 'spell_type', None) is not None and 'RITUAL' in str(c.spell_type)
    return True  # 未知类型默认匹配
