"""_core — 由 atom_extractor.py 拆出"""

import re
from model.card import (
    Card, AtomEffect, ScopeCondition, Rider, BattlePosition, TargetOwner,
)
from parser.scope_extractor import extract_scope
from parser.anaphoric_resolver import resolve_anaphoric_references, extract_antecedent_scope

from ._atoms_a_n import (
    _extract_atoms_a, _extract_atoms_b, _extract_atoms_c,
    _extract_atoms_d, _extract_atoms_e, _extract_atoms_f,
    _extract_atoms_g, _extract_atoms_h, _extract_atoms_i,
    _extract_atoms_j, _extract_atoms_k, _extract_atoms_l,
    _extract_atoms_m, _extract_atoms_n,
)
from ._protection import _extract_protection
from ._misc_atoms import _extract_misc_atoms
from ._place import _extract_place
from ._ss import _extract_ss
from ._removal import _extract_removal
from ._negate import _extract_negate
from ._lock import _extract_lock
from ._bare_atoms import _extract_bare_atoms
from ._self_destruct import _extract_self_destruct_consequence
from ._annotate import _annotate_return_position, annotate_data_source, _annotate_source_locations_and
from parser.atom_missing import _extract_missing_atoms

def extract_atoms(text: str, card: Card, condition_text: str = "", trigger_condition=None) -> list[AtomEffect]:
    """从效果文本中提取所有原子效果
    P54-ARCH-3: 照应词指代链解析——在scope提取前解析"那些怪兽"等指代
    trigger_condition: 所属Effect的触发条件（补充19：PASSIVE类不提取NEGATE原子）
    """
    atoms: list[AtomEffect] = []

    # Save original text before anaphoric resolution — some patterns
    # (e.g. TARGET_REDIRECT) depend on exact phrasing that the resolver removes
    _original_text = text

    # P54-ARCH-3: 解析照应词指代
    anaphoric_result = resolve_anaphoric_references(text, text, "")
    if anaphoric_result["consumed_count"] > 0:
        text = anaphoric_result["modified_text"]
        _anaphoric_scope = anaphoric_result.get("resolved_scope", [])
        _anaphoric_pos = anaphoric_result.get("apply_to_atoms_after_position", -1)
    else:
        _anaphoric_scope = []
        _anaphoric_pos = -1

    is_negate = _is_negate_context(text)

    _extract_atoms_a(atoms, text, card, is_negate, condition_text, _original_text, _anaphoric_pos)
    _extract_atoms_b(atoms, text, card, is_negate, condition_text, _original_text, _anaphoric_pos)
    _extract_atoms_c(atoms, text, card, is_negate, condition_text, _original_text, _anaphoric_pos)
    _extract_atoms_d(atoms, text, card, is_negate, condition_text, _original_text, _anaphoric_pos)
    _extract_atoms_e(atoms, text, card, is_negate, condition_text, _original_text, _anaphoric_pos)
    _extract_atoms_f(atoms, text, card, is_negate, condition_text, _original_text, _anaphoric_pos)
    _extract_atoms_g(atoms, text, card, is_negate, condition_text, _original_text, _anaphoric_pos, trigger_condition)
    _extract_atoms_h(atoms, text, card, is_negate, condition_text, _original_text, _anaphoric_pos)
    _extract_atoms_i(atoms, text, card, is_negate, condition_text, _original_text, _anaphoric_pos)
    _extract_atoms_j(atoms, text, card, is_negate, condition_text, _original_text, _anaphoric_pos)
    _extract_atoms_k(atoms, text, card, is_negate, condition_text, _original_text, _anaphoric_pos)
    _extract_atoms_l(atoms, text, card, is_negate, condition_text, _original_text, _anaphoric_pos)
    _extract_atoms_m(atoms, text, card, is_negate, condition_text, _original_text, _anaphoric_pos)
    _extract_atoms_n(atoms, text, card, is_negate, condition_text, _original_text, _anaphoric_pos)
    # O. 补充24
    _extract_misc_atoms(atoms, text, card, _anaphoric_pos, _original_text)
    _extract_bare_atoms(atoms, text, card, condition_text)

    # P50-P57: 补完所有缺失的15个原子提取
    from parser.atom_missing import _extract_missing_atoms
    _extract_missing_atoms(atoms, text, card)

    # P57-FIX-2: 效果副作用自毁
    _extract_self_destruct_consequence(atoms, text, card)

    # P56-FIX-2: RETURN_TO_DECK 位置子类型标记
    _annotate_return_position(atoms, text)

    # P54-ARCH-3: 照应词scope注入
    if _anaphoric_scope:
        for atom in atoms:
            if not hasattr(atom, 'scopes_groups') or not atom.scopes_groups:
                atom.scopes_groups = [_anaphoric_scope] if _anaphoric_scope else []
            else:
                for sg in atom.scopes_groups:
                    for s in _anaphoric_scope:
                        if s not in sg:
                            sg.append(s)

    # P56-ARCH-4: 后处理
    annotate_data_source(atoms)
    # P44-GAP-3C: "各" AND来源检测
    _annotate_source_locations_and(text, atoms)

    # 分类标签盖章：动作原子从 catalog 盖 category（触发/频率/声明原子在各自创建点显式盖）
    _stamp_atom_categories(atoms)

    # 2026-08-16 全池审计#2: 去重——同一效果内完全相同的动作原子（双提取：同一子句被多个
    # 提取器命中，如 魔神火焰炮 DESTROY_MASS×2 / 昆虫机甲铠 EQUIP_SELF×2）。
    # 仅去 type+sub_type+value+quantity+source+scope 全同者；真多动作（不同值/scope）不受影响。
    atoms = _dedup_identical_atoms(atoms)

    return atoms


def _dedup_identical_atoms(atoms):
    """去重完全相同的动作原子（双提取产物）。is_meta 原子保留（SELF_LOCK 每锁一条等）。"""
    seen = set()
    out = []
    for a in atoms:
        if a.is_meta:
            out.append(a)
            continue
        key = (a.type, a.sub_type, a.base_value, a.quantity,
               tuple(sorted(a.source_locations)), str(a.scopes_groups))
        if key not in seen:
            seen.add(key)
            out.append(a)
    return out


def _stamp_atom_categories(atoms: list) -> None:
    """给原子实例打上 category 标签（2026-08-11，消灭「文档宣称 vs 代码缺失」漂移）。

    已带 category 的原子跳过（触发/频率/声明原子在创建点显式盖的优先）。
    """
    from registry.atom_catalog import ATOM_CATALOG
    for a in atoms:
        if a.category:
            continue
        spec = ATOM_CATALOG.get(a.type)
        a.category = spec.category if spec else "misc"


# P55-ARCH-4: parse_atoms 别名，与 spec 文档中的函数名一致


def parse_atoms(text: str, card: Card, trigger_condition=None) -> list[AtomEffect]:
    """parse_atoms 是 extract_atoms 的别名（P55-ARCH-4 spec 文档使用此名称）。"""
    return extract_atoms(text, card, trigger_condition=trigger_condition)


def _is_negate_context(text: str) -> bool:
    """精确判定否定语义上下文"""
    if re.search(r'(?:那个|该|那次).{0,5}(?:效果|发动|召唤).{0,5}无效', text):
        if re.search(r'破坏', text):
            return True
    if re.search(r'(?:无效|不能发动).{0,10}(?:那个|该|那次)', text):
        return True
    if re.search(r'(?:那次|那个).{0,5}(?:特殊召唤|召唤).{0,5}无效', text):
        return True
    if re.search(r'不能对应.{0,10}发动', text):
        return True
    return False
