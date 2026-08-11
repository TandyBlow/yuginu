"""_declaration_access — Card 级声明原子统一访问 helper。

2026-08-10：原 10 个 Card 散字段迁移为声明原子后，声明原子挂在合成"声明 Effect"
的 .atoms；2026-08-11 ceffects 二维化后位于 ceffects[0][0]（行0=效果外原子，
id=0 + trigger=RITUAL_CONDITION，由 parser 构建）。各维度（ISD/SYN/MAT/ACC/COH/ICP）
通过本模块读取，避免在消费者里散落遍历逻辑。
"""

from typing import Any, Optional
from ._dataclass_atoms import AtomEffect
from ._enums_trigger import TriggerCondition
from ._dataclass_card import ROW_DECLARATION


def _declaration_effect(card):
    """定位卡级声明 Effect：ceffects[0][0]（行0=效果外原子，恒一列）。未解析卡行0为空→None。"""
    if card.ceffects[ROW_DECLARATION]:
        return card.ceffects[ROW_DECLARATION][0]
    return None


def _declaration_atoms(card) -> list[AtomEffect]:
    eff = _declaration_effect(card)
    return eff.atoms if eff is not None else []


def declaration_atoms_by_type(card, *types: str) -> list[AtomEffect]:
    """按类型过滤声明原子（*types 为 OR 匹配）。"""
    atoms = _declaration_atoms(card)
    if not atoms:
        return []
    if not types:
        return list(atoms)
    return [a for a in atoms if a.type in types]


def has_declaration(card, atom_type: str) -> bool:
    """是否存在某类型声明原子（如 CANNOT_NORMAL_SUMMON）。"""
    return any(a.type == atom_type for a in _declaration_atoms(card))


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


def material_requirement(card):
    """取卡级素材要求（MATERIAL_REQUIREMENT 声明原子的 payload，MaterialRequirement 对象）。

    2026-08-11：Card.material_requirement 字段迁移为声明原子后，各维度（ISD/SYN/ACC/MAT/EFF）
    经此访问器读取，避免散落遍历逻辑。无素材要求或未解析卡返回 None。
    """
    return declaration_payload(card, "MATERIAL_REQUIREMENT")
