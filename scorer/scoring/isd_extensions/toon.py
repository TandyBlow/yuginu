"""isd_extensions.toon — 由 split_isd_extensions.py 从 isd_extensions.py 逐字切出。"""

from utils import clamp
from model.card import Card, Effect, TriggerCondition, AtomEffect, TargetOwner
from database.card_db import TYPE_TOON
import re

def toon_isd_multiplier(card: Card, deck: list[Card]) -> float:
    """
    Toon怪兽ISD乘数。
    spec §4.1.2: toon_dependency_discount = 0.85（需卡通世界在场才安全）
    返回值 ∈ {0.85, 1.0}，非Toon卡返回1.0（无影响）。
    """
    if not bool(card.ctype & TYPE_TOON):
        return 1.0
    # 卡通世界被破坏时自身破坏 → 稳定性依赖 → ISD ×0.85
    return 0.85


def toon_isd_adjustment(card: Card, deck: list[Card]) -> float:
    """
    兼容旧接口：返回toon调整值（0.0），实际乘数由toon_isd_multiplier提供。
    保留供acc.py及外部调用，不再使用加法模式。
    """
    return 0.0


def toon_obb_bonus(card: Card, opponent_deck: list[Card]) -> float:
    """
    Toon怪兽OBB直接攻击溢价。
    spec §4.1.2: toon_direct_attack_bonus = 当对方无卡通怪兽时+0.5（直接攻击能力）
    """
    if not bool(card.ctype & TYPE_TOON):
        return 0.0
    # 检查对手卡组中是否有卡通怪兽
    has_opponent_toon = any(
        bool(c.ctype & TYPE_TOON) for c in opponent_deck
    )
    if not has_opponent_toon:
        return 0.5  # 直接攻击对手玩家
    return 0.0

# P45-GAP-XYZCHANGE: 超量叠放替代ISD路径（GAP-12修复）
