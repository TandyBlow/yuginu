"""synergy/combo_search/atoms.py — atom 类型检查 / scope 匹配 helper。"""
from typing import List, Optional

from registry.atom_catalog import ATOM_CATALOG
from database.card_db import TYPE_MONSTER, TYPE_RITUAL, TYPE_FUSION, TYPE_SYNCHRO, TYPE_XYZ, TYPE_LINK

# §8.2 终场阻抗 atom 判定：读 atom_catalog 的 category（单一数据源），
# 避免硬编码 atom 名单与 catalog 脱节。base_value>0 排除自伤类 removal
# （SELF_RETURN_TO_HAND / GIVE_CONTROL_TO_OPPONENT）。
_DISRUPT_CATEGORIES = ("removal", "negate", "lock")


def _is_disruption_atom(atom) -> bool:
    if not atom.type:
        return False
    spec = ATOM_CATALOG.get(atom.type)
    return bool(spec) and spec.category in _DISRUPT_CATEGORIES and spec.base_value > 0


def _race_attr_eq(scope_val: str, card_val: Optional[str]) -> bool:
    """RACE/ATTRIBUTE 同值判定，容错"族/属性"后缀在 scope 与 card 间的不一致。"""
    if not card_val:
        return False
    return scope_val == card_val or scope_val in card_val or card_val in scope_val


def has_atom_type(effect, atom_type: str) -> bool:
    """检查Effect中是否包含指定类型的原子效果"""
    for atom in effect.atoms:
        if atom.type == atom_type:
            return True
    return False


def has_any_atom_type(effect, atom_types: List[str]) -> bool:
    """检查Effect中是否包含指定类型列表中的任意原子效果
    spec §3.3 签名: has_any_atom_type(effect, ["NEGATE", "REMOVAL", "LOCK"])
    """
    for atom in effect.atoms:
        if atom.type in atom_types:
            return True
    return False


def _scope_matches_card(atom, target_card):
    """检查 atom 的 scopes_groups 是否匹配 target_card。
    scope group 语义：同一 [] 内 AND，不同 [] 间 OR。
    无 scope 约束 = 泛用，匹配一切。"""
    if not atom.scopes_groups:
        return True
    for scopes in atom.scopes_groups:
        group_match = True
        for scope in scopes:
            if not _check_single_scope(scope, target_card):
                group_match = False
                break
        if group_match:
            return True
    return False


def _check_single_scope(scope, target_card):
    """检查单个 scope condition 是否命中目标卡"""
    st = scope.scope_type if hasattr(scope, 'scope_type') else ""
    sv = scope.value if hasattr(scope, 'value') else ""
    if st in ("ARCHETYPE", "ARCHETYPE_MONSTER", "ARCHETYPE_CARD") and sv in target_card.archetypes:
        return True
    elif st == "RACE":
        op = getattr(scope, 'operator', 'EQ')
        same = _race_attr_eq(sv, target_card.race)
        return (not same) if op == "NEQ" else same
    elif st == "ATTRIBUTE":
        op = getattr(scope, 'operator', 'EQ')
        same = _race_attr_eq(sv, target_card.attribute)
        return (not same) if op == "NEQ" else same
    elif st == "CARD_TYPE" and sv == "MONSTER" and target_card.card_type and target_card.card_type_name == "MONSTER":
        return True
    elif st == "CARD_TYPE" and sv == "SPELL" and target_card.card_type and target_card.card_type_name == "SPELL":
        return True
    elif st == "CARD_TYPE" and sv == "TRAP" and target_card.card_type and target_card.card_type_name == "TRAP":
        return True
    elif st == "EXACT_NAME" and sv == target_card.name:
        return True
    elif st == "MONSTER_CARD_TYPE_SINGLE" and (target_card.card_type & TYPE_MONSTER):
        tm = {'RITUAL':TYPE_RITUAL,'FUSION':TYPE_FUSION,'SYNCHRO':TYPE_SYNCHRO,'XYZ':TYPE_XYZ,'LINK':TYPE_LINK}
        if target_card.card_type & tm.get(sv, 0):
            return True
    return False
