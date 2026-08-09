"""_declaration_access — Card 级声明原子（declaration_atoms）统一访问 helper。

2026-08-09：原 10 个 Card 散字段（named_references/cannot_be_* 等）迁移为声明原子后，
各维度（ISD/SYN/MAT/ACC/COH/ICP）通过本模块读取，避免在消费者里散落遍历逻辑。
"""

from typing import Any, Iterable, Optional
from ._dataclass_atoms import AtomEffect
from ._dataclass_scopes import ScopeCondition


def declaration_atoms_by_type(card, *types: str) -> list[AtomEffect]:
    """按类型过滤声明原子（*types 为 OR 匹配）。"""
    if not card.declaration_atoms:
        return []
    if not types:
        return list(card.declaration_atoms)
    return [a for a in card.declaration_atoms if a.type in types]


def has_declaration(card, atom_type: str) -> bool:
    """是否存在某类型声明原子（如 CANNOT_NORMAL_SUMMON）。"""
    return any(a.type == atom_type for a in card.declaration_atoms)


def declaration_names(card, atom_type: str) -> set[str]:
    """收集某类型声明原子 scope 中的卡名/字段名集合（如 NAME_REFERENCE / FIELD_SLOT_LIMIT）。"""
    result: set[str] = set()
    for a in declaration_atoms_by_type(card, atom_type):
        for group in a.scopes_groups:
            for sc in group:
                if getattr(sc, 'value', ''):
                    result.add(sc.value)
    return result


def declaration_first_name(card, atom_type: str) -> str:
    """取某类型声明原子的首个 scope 卡名（如 RITUAL_SPELL_REQUIRED / TREATED_AS_NAME）。"""
    for a in declaration_atoms_by_type(card, atom_type):
        for group in a.scopes_groups:
            for sc in group:
                if getattr(sc, 'value', ''):
                    return sc.value
    return ""


def declaration_pairs(card, atom_type: str) -> list[tuple[str, int]]:
    """收集 (卡名, 数量) 对（如 FIELD_SLOT_LIMIT / EQUIPMENT_CAP 的 dict 语义）。"""
    result: list[tuple[str, int]] = []
    for a in declaration_atoms_by_type(card, atom_type):
        for group in a.scopes_groups:
            for sc in group:
                if getattr(sc, 'value', ''):
                    result.append((sc.value, int(a.quantity or 1)))
    return result


def declaration_payload(card, atom_type: str) -> Optional[Any]:
    """取某类型声明原子的 rich payload（如 CONDITIONAL_SELF_DESTRUCT 的 ConditionalSelfDestruct 对象）。"""
    for a in declaration_atoms_by_type(card, atom_type):
        if a.declaration_payload is not None:
            return a.declaration_payload
    return None
