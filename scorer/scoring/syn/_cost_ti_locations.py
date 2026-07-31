"""_cost_ti_locations — 由 syn.py 拆出(含 3 巨函数手术产物)"""

from typing import Dict, List, Optional, Set, Tuple

from model.card import (
    Card, CardType, MonsterType, Effect, TriggerCondition, AtomEffect,
    CostAtom, CostEvent, ScopeCondition, TriggerConstraint,
    TargetType, TimingWord, DISCARD_SUBTYPE_COST_TYPES,
)


def get_scope_locations(scopes_groups):
    """从scopes_groups中提取位置信息

    检查scopes_groups中是否有scope_type为LOCATION的条件，
    返回匹配的位置名列表。

    Args:
        scopes_groups: List[List[ScopeCondition]]

    Returns:
        Set[str]
    """
    locations = set()
    for group in scopes_groups:
        for sc in group:
            if hasattr(sc, 'scope_type') and sc.scope_type in (
                'LOCATION', 'SOURCE_LOCATION', 'TARGET_LOCATION'
            ):
                locations.add(sc.value.upper() if hasattr(sc, 'value') and sc.value else '')
    return locations


def get_cost_target_location(cost):
    """确定cost产生的"可利用目标"的位置

    根据cost类型推断目标卡移动到的区域。

    Args:
        cost: CostAtom

    Returns:
        str: 位置名（GY/BANISH/HAND/DECK/FIELD等）
    """
    loc_map = {
        "COST_BANISH_SELF_FROM_GY": "BANISH",
        "COST_BANISH_SELF_FROM_FIELD": "BANISH",
        "COST_BANISH_SELF": "BANISH",
        "COST_BANISH": "BANISH",
        "COST_BANISH_FROM_HAND": "BANISH",
        "COST_BANISH_FROM_DECK_NAMED": "BANISH",
        "COST_SEND_SELF_TO_GY_FROM_HAND": "GY",
        "COST_SEND_TO_GY": "GY",
        "COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY": "GY",
        "COST_DISCARD": "GY",
        "COST_RETURN_TO_HAND": "HAND",
        "COST_RETURN_TO_DECK": "DECK",
        "COST_TRIBUTE": "GY",
        "COST_TRIBUTE_SELF": "GY",
        "COST_DESTROY_OWN": "GY",
        "COST_DETACH_XYZ_MATERIAL": "GY",
        "COST_REMOVE_COUNTERS": "FIELD",
    }
    if cost.type in DISCARD_SUBTYPE_COST_TYPES:
        # P58: COST_DISCARD 限定子类型 → 丢弃目标进墓地（与 COST_DISCARD 同位置）
        return "GY"
    return loc_map.get(cost.type, "FIELD")


def extract_target_card_info_from_cost(cost, card):
    """从cost原子和C中提取被移动卡的信息

    Args:
        cost: CostAtom
        card: 卡C（Card对象）

    Returns:
        dict: 含card_name, race, attribute, level, archetype等
    """
    info = {
        'card_name': card.name,
        'race': card.race,
        'attribute': card.attribute,
        'level': card.level,
        'archetype': list(card.archetypes)[0] if card.archetypes else '',
        'card_type': card.card_type.name if hasattr(card.card_type, 'name') else '',
    }
    # 若cost的scope约束指明了特定卡名，则覆盖
    if cost.scope_constraints:
        for sc in cost.scope_constraints:
            if hasattr(sc, 'scope_type') and sc.scope_type == 'EXACT_NAME':
                info['card_name'] = sc.value if hasattr(sc, 'value') else info['card_name']
            if hasattr(sc, 'scope_type') and sc.scope_type == 'ARCHETYPE':
                info['archetype'] = sc.value if hasattr(sc, 'value') else info['archetype']
    return info


def effect_uses_location_as_source(effect, location):
    """判断效果是否以指定位置为操作源（spec P54-FIX-2 语义）

    例：伽拉忒亚效果②"以自己除外状态的1只机械族怪兽为对象"
    → 检测到location='BANISH'且atom.source_locations含BANISH
    或atom.targets_how==OBJECT且atom.scopes_groups含BANISH位置。

    Args:
        effect: Effect对象
        location: str（如"GY" / "BANISH" / "HAND" / "DECK"）

    Returns:
        bool
    """
    loc_upper = location.upper()
    for atom in effect.atoms:
        if hasattr(atom, 'source_locations') and atom.source_locations:
            if loc_upper in {s.upper() for s in atom.source_locations}:
                return True
        # 检测取对象路径："以[N区域]的[scope]为对象"
        if hasattr(atom, 'targets_how') and atom.targets_how == TargetType.OBJECT:
            scope_locs = get_scope_locations(getattr(atom, 'scopes_groups', []))
            if loc_upper in scope_locs:
                return True
        # 检测target_location字段
        if hasattr(atom, 'target_location') and atom.target_location:
            if loc_upper in atom.target_location.upper():
                return True
    return False


def scope_matches_target_card(scope, target_card_info):
    """检查scope是否匹配目标卡信息（spec P54-FIX-2）

    Args:
        scope: ScopeCondition或list[ScopeCondition]
        target_card_info: dict（含card_name, race, attribute, level, archetype）

    Returns:
        bool
    """
    scopes = scope if isinstance(scope, list) else [scope]
    for sc in scopes:
        st = sc.scope_type if hasattr(sc, 'scope_type') else ''
        sv = sc.value if hasattr(sc, 'value') else ''
        if st == 'EXACT_NAME' and sv and sv == target_card_info.get('card_name', ''):
            return True
        if st == 'ARCHETYPE' and sv and sv == target_card_info.get('archetype', ''):
            return True
        if st == 'RACE' and sv and sv.upper() == target_card_info.get('race', '').upper():
            return True
        if st == 'ATTRIBUTE' and sv and sv.upper() == target_card_info.get('attribute', '').upper():
            return True
        if st == 'CARD_TYPE' and sv and sv.upper() == target_card_info.get('card_type', '').upper():
            return True
    return False
