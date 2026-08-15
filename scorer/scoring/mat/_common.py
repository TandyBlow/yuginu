"""_common — 由 mat.py 拆出(surgery 后切片)"""

from database.card_db import TYPE_MONSTER, TYPE_SPELL, TYPE_TRAP
from math import comb
import re
from model.card import Card, TriggerCondition, ROW_MAIN, all_atoms, iter_effect_groups_full, meta_value
from database.card_db import TYPE_COUNTER
from utils import clamp

def _profile_opponent(opp: list[Card]) -> dict:
    """构建对手卡组画像"""
    monsters = [c for c in opp if c.ctype & TYPE_MONSTER]
    spells = [c for c in opp if c.ctype & TYPE_SPELL]
    traps = [c for c in opp if c.ctype & TYPE_TRAP]

    return {
        "monster_count": len(monsters),
        "spell_count": len(spells),
        "trap_count": len(traps),
        "avg_atk": sum(c.catk for c in monsters if c.catk) / max(len([c for c in monsters if c.catk]), 1),
        "max_atk": max((c.catk for c in monsters if c.catk), default=0),
        "handtraps": sum(1 for c in opp for m, full, _ in iter_effect_groups_full(c, ROW_MAIN)
                         if meta_value(full, 'SPELL_SPEED', 1) >= 2
                         and (meta_value(full, 'FROM_HAND_ACTIVATION', None) or {}).get('mentions_hand')),
        "negates": sum(1 for c in opp for a in all_atoms(c, ROW_MAIN)
                       if a.type and a.type.startswith("NEGATE")),
        "removals": sum(1 for c in opp for a in all_atoms(c, ROW_MAIN)
                        if a.type in ("DESTROY", "BANISH", "BANISH_FACEDOWN",
                                      "SPIN", "BOUNCE", "TRIBUTE", "SEND_TO_GY")),
        "floodgates": sum(1 for c in opp for a in all_atoms(c, ROW_MAIN)
                          if a.type and a.type.startswith("LOCK")),
        "has_counter_trap": any(c.ctype & TYPE_COUNTER for c in traps),
        "destroy_count": sum(1 for c in opp for a in all_atoms(c, ROW_MAIN)
                              if a.type in ("DESTROY", "DESTROY_MASS", "DESTROY_MULTI")),
        "archetypes": set().union(*(c.carchetypes for c in opp)),
    }


# ===== DB: Disruption Bypass (§6.1) =====


def expected_hand_prob(count_in_deck: int, deck_size: int = 40, hand_size: int = 5) -> float:
    """§6.1: 计算对手在初始手牌中至少持有1张特定卡的概率

    expected_hand_prob = 1 - C(deck_size - count_in_deck, hand_size) / C(deck_size, hand_size)

    默认40卡构筑、先攻5张手牌。
    """
    if count_in_deck <= 0 or count_in_deck > deck_size:
        return 0.0
    if count_in_deck > deck_size - hand_size:
        return 1.0
    return 1.0 - comb(deck_size - count_in_deck, hand_size) / comb(deck_size, hand_size)


def estimate_opponent_removal_density(O: list[Card]) -> float:
    """估算对手卡组中有去除效果的卡密度
    默认值≈0.35（现代游戏王环境中约35%的卡有去除/干扰能力）
    """
    removals = sum(1 for c in O for a in all_atoms(c, ROW_MAIN)
                   if a.type in ("DESTROY", "BANISH", "BANISH_FACEDOWN",
                                 "SPIN", "BOUNCE", "TRIBUTE", "SEND_TO_GY"))
    return removals / max(len(O), 1)
