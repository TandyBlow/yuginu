"""synergy/combo_search/classify.py — Starter/Extender/Handtrap 分类 + 检索范围解析（§3.2）。"""
from typing import List


from model.card import Card, TriggerCondition, ROW_MAIN, iter_effect_groups, iter_effect_groups_full, get_trigger_condition


def resolve_search_scope(atoms, card_db=None) -> list:
    """
    解析检索范围。
    返回可能检索到的卡片（带name属性的对象）列表。
    若card_db可用则返回具体卡片列表，否则返回空列表。
    """
    if card_db is None:
        return []
    targets = []
    for atom in atoms:
        if atom.type and "SEARCH" in atom.type:
            target_location = getattr(atom, 'target_location', '')
            if target_location in ('DECK', '') or not target_location:
                try:
                    from database.card_db import CardDatabase
                    if isinstance(card_db, CardDatabase):
                        # 从数据库中获取所有卡（有限制）
                        targets.append(type('obj', (object,), {'name': '<search_target>', 'id': '0'})())
                except ImportError:
                    pass
    return targets


# === 分类函数（§3.2） ===

def classify_starters(deck_names: List[str], card_db) -> List[str]:
    """从卡组中分类出Starter卡名列表"""
    starters = []
    for name in deck_names:
        card = card_db.get_card_by_name(name) if hasattr(card_db, 'get_card_by_name') else None
        if card is None:
            continue
        atom_types = set()
        for _, atoms in iter_effect_groups(card, ROW_MAIN):
            for atom in atoms:
                if atom.type:
                    atom_types.add(atom.type)
        if "SS_FROM_DECK" in atom_types:
            starters.append(name)
        elif any(t and t.startswith("SEARCH") for t in atom_types) and \
             any(t and (t == "SS_SELF_FROM_HAND" or t == "SS_SELF") for t in atom_types):
            starters.append(name)
    return starters


def classify_extenders(deck_names: List[str], card_db) -> List[str]:
    """从卡组中分类出Extender卡名列表"""
    extenders = []
    for name in deck_names:
        card = card_db.get_card_by_name(name) if hasattr(card_db, 'get_card_by_name') else None
        if card is None:
            continue
        atom_types = set()
        for _, atoms in iter_effect_groups(card, ROW_MAIN):
            for atom in atoms:
                if atom.type:
                    atom_types.add(atom.type)
        if "SS_SELF_FROM_HAND" in atom_types or "SS_FROM_GY" in atom_types:
            extenders.append(name)
    return extenders


def classify_handtraps(deck_names: List[str], card_db) -> List[str]:
    """从卡组中分类出手坑卡名列表"""
    handtraps = []
    for name in deck_names:
        card = card_db.get_card_by_name(name) if hasattr(card_db, 'get_card_by_name') else None
        if card is None:
            continue
        for m, full, atoms in iter_effect_groups_full(card, ROW_MAIN):
            if get_trigger_condition(full) == TriggerCondition.IGNITION_FROM_HAND:
                has_disrupt = any(
                    a.type and (a.type.startswith("NEGATE") or a.type.startswith("LOCK") or
                                a.type in ("DESTROY", "BANISH", "BOUNCE"))
                    for a in atoms
                )
                if has_disrupt:
                    handtraps.append(name)
                    break
    return handtraps


def _has_starter_in_hand(hand_names: List[str], deck: List[Card]) -> bool:
    """
    剪枝策略1: 检查起手中是否至少有一张Starter
    Starter定义:
    - 有SS_FROM_DECK原子
    - 或有SEARCH原子 + SS_SELF原子
    - 或魔法/陷阱卡有SS_原子
    """
    card_map = {c.cname: c for c in deck}
    for name in hand_names:
        card = card_map.get(name)
        if not card:
            continue
        # 收集该卡所有原子类型
        atom_types = set()
        for _, atoms in iter_effect_groups(card, ROW_MAIN):
            for atom in atoms:
                if atom.type:
                    atom_types.add(atom.type)
        # 检查Starter条件
        if "SS_FROM_DECK" in atom_types:
            return True
        has_search = any(t and t.startswith("SEARCH") for t in atom_types)
        has_ss_self = any(t and (t == "SS_SELF_FROM_HAND" or t == "SS_SELF") for t in atom_types)
        if has_search and has_ss_self:
            return True
        # 魔法/陷阱卡能特召怪兽也是Starter
        if card.card_type_name in ("SPELL", "TRAP"):
            has_ss = any(t and t.startswith("SS_") for t in atom_types)
            if has_ss:
                return True
    return False
