"""_cond_util — 由 acc.py 拆出"""


from typing import List, Optional, Tuple
from model.card import Card, TriggerCondition, SummonOrigin, StapleCard
from database.card_db import TYPE_RITUAL
from utils import clamp
import re

def matches_card_type_str(c: Card, card_type_str: str) -> bool:
    """检查卡片c是否匹配card_type_str描述"""
    ct = c.ctype
    if card_type_str in ('魔法', 'SPELL', '魔法卡'):
        return ct.name == 'SPELL'
    elif card_type_str in ('陷阱', 'TRAP', '陷阱卡'):
        return ct.name == 'TRAP'
    elif card_type_str in ('怪兽', 'MONSTER', '怪兽卡'):
        return ct.name == 'MONSTER'
    elif card_type_str in ('魔法·陷阱', '魔法·陷阱卡', '魔法或陷阱卡'):
        return ct.name in ('SPELL', 'TRAP')
    elif card_type_str in ('仪式魔法', '仪式魔法卡', 'RITUAL'):
        return ct.name == 'SPELL' and (c.ctype & TYPE_RITUAL)
    return True  # 未知类型默认匹配
