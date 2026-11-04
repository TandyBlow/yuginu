"""_search_util — 由 acc.py 拆出"""


from typing import List, Optional, Tuple
from model.card import Card, TriggerCondition, SummonOrigin, StapleCard
from database.card_db import (TYPE_MONSTER, TYPE_NORMAL, TYPE_EFFECT, TYPE_FUSION,
                              TYPE_SYNCHRO, TYPE_XYZ, TYPE_LINK, TYPE_RITUAL, TYPE_PENDULUM,
                              TYPE_SPIRIT, TYPE_TUNER, TYPE_GEMINI, TYPE_FLIP, TYPE_TOON, TYPE_UNION)
from utils import clamp
import re

def _search_cn_card_type_matches(card_type_name: str, scope_value: str) -> bool:
    """CARD_TYPE中文值匹配"""
    if scope_value in ("魔法·陷阱卡", "魔法卡或陷阱卡"):
        return card_type_name in ("SPELL", "TRAP")
    elif scope_value in ("魔法卡",):
        return card_type_name == "SPELL"
    elif scope_value in ("陷阱卡",):
        return card_type_name == "TRAP"
    elif scope_value in ("怪兽卡", "怪兽"):
        return card_type_name == "MONSTER"
    return False


def _search_scope_allows_card_type(card_type_name: str, scopes_groups) -> bool:
    """检查scope是否允许C的卡片类型"""
    if not scopes_groups:
        return True
    for sg in scopes_groups:
        group_ok = True
        has_card_type = False
        for s in sg:
            st = getattr(s, 'scope_type', '')
            sv = getattr(s, 'value', '')
            if st == 'CARD_TYPE':
                has_card_type = True
                if sv == 'MONSTER':
                    if card_type_name != 'MONSTER':
                        group_ok = False
                        break
                elif sv in {"MONSTER", "SPELL", "TRAP"}:
                    if sv != card_type_name:
                        group_ok = False
                        break
                elif not _search_cn_card_type_matches(sv):
                    group_ok = False
                    break
        if group_ok and has_card_type:
            return True
        if group_ok and not has_card_type:
            # 该 group 无 CARD_TYPE 约束 → 不限制卡片类型，通过
            return True
    return False


def _search_scope_matches_card(card, card_type_name: str, atom_scopes_groups) -> bool:
    """检查C是否匹配atom的scope（OR-of-AND语义）"""
    """检查C是否匹配atom的scope（OR-of-AND语义）"""
    if not atom_scopes_groups:
        return True
    for sg in atom_scopes_groups:
        all_match = True
        for s in sg:
            st = getattr(s, 'scope_type', '')
            sv = getattr(s, 'value', '')
            if st == 'ARCHETYPE' or st == 'ARCHETYPE_MONSTER' or st == 'ARCHETYPE_CARD':
                if sv not in card.carchetypes:
                    all_match = False
                    break
            elif st == 'EXACT_NAME':
                if sv != card.cname:
                    all_match = False
                    break
            elif st == 'RACE':
                op = getattr(s, 'operator', 'EQ')
                eq_hit = (sv in card.crace)
                if (eq_hit == (op == 'NEQ')):
                    all_match = False
                    break
            elif st == 'ATTRIBUTE':
                op = getattr(s, 'operator', 'EQ')
                eq_hit = (sv in card.cattr)
                if (eq_hit == (op == 'NEQ')):
                    all_match = False
                    break
            elif st == 'LEVEL_EXACT':
                lv = getattr(card, 'clevel', None) or getattr(card, 'crank', None) or 0
                if str(lv) != sv:
                    all_match = False
                    break
            elif st == 'CARD_TYPE':
                if not (sv == 'MONSTER' and card_type_name == 'MONSTER') and \
                   not (sv in {"MONSTER", "SPELL", "TRAP"} and sv == card_type_name) and \
                   not _search_cn_card_type_matches(sv):
                    all_match = False
                    break
            elif st == 'MONSTER_CARD_TYPE' or st == 'MONSTER_CARD_TYPE_SINGLE':
                MONSTER_TYPE_CN_TO_BIT = {
                    "通常怪兽": TYPE_NORMAL, "效果怪兽": TYPE_EFFECT,
                    "融合怪兽": TYPE_FUSION, "同调怪兽": TYPE_SYNCHRO,
                    "超量怪兽": TYPE_XYZ, "链接怪兽": TYPE_LINK,
                    "连接怪兽": TYPE_LINK, "仪式怪兽": TYPE_RITUAL,
                    "灵摆怪兽": TYPE_PENDULUM,
                    "NORMAL": TYPE_NORMAL, "EFFECT": TYPE_EFFECT,
                    "FUSION": TYPE_FUSION, "SYNCHRO": TYPE_SYNCHRO,
                    "XYZ": TYPE_XYZ, "LINK": TYPE_LINK,
                    "RITUAL": TYPE_RITUAL, "PENDULUM": TYPE_PENDULUM,
                }
                bit = MONSTER_TYPE_CN_TO_BIT.get(sv, 0)
                if not (card.ctype & TYPE_MONSTER) or not (card.ctype & bit):
                    all_match = False
                    break
            elif st == 'LEVEL':
                op = getattr(s, 'operator', 'EQ')
                lv = getattr(card, 'clevel', None) or 0
                val = int(sv)
                if op == 'LTE':
                    if not (lv <= val):
                        all_match = False; break
                elif op == 'GTE':
                    if not (lv >= val):
                        all_match = False; break
                else:
                    if lv != val:
                        all_match = False; break
            elif st == 'ATK_RANGE':
                atk = getattr(card, 'catk', None) or 0
                try:
                    min_val = int(getattr(s, 'min', 0) or 0)
                    max_val = int(getattr(s, 'max', 99999) or 99999)
                except (ValueError, TypeError):
                    min_val, max_val = 0, 99999
                if not (min_val <= atk <= max_val):
                    all_match = False; break
            elif st == 'ABILITY':
                ability_map = {
                    'SPIRIT': bool(card.ctype & TYPE_SPIRIT),
                    'TUNER': bool(card.ctype & TYPE_TUNER),
                    'GEMINI': bool(card.ctype & TYPE_GEMINI),
                    'FLIP': bool(card.ctype & TYPE_FLIP),
                    'TOON': bool(card.ctype & TYPE_TOON),
                    'UNION': bool(card.ctype & TYPE_UNION),
                }
                if not ability_map.get(sv, False):
                    all_match = False
                    break
            elif st == 'ANY_MONSTER':
                # spec: 必须为怪兽卡
                if card_type_name != 'MONSTER':
                    all_match = False
                    break
            elif st == 'ANY_CARD':
                # spec: 任意卡片均匹配 → 通过
                pass
            # 其他scope类型：默认允许通过
        if all_match:
            return True
    return False
