"""resolvers_atoms — 由 anaphoric_resolver.py 拆出"""

import re
import logging
from typing import Optional
from model.card import AtomEffect, ScopeCondition

from .resolvers_text import resolve_anaphoric_references

def resolve_anaphoric_references_in_atoms(
    amplification_atoms: list[AtomEffect],
    condition_text: str,
    cost_text: str = ""
) -> list[AtomEffect]:
    """P55-ARCH-4: 解析 amplification 原子中的照应词引用

    对 AmplificationCondition 中的照应词（如"那些怪兽"）进行 antecedent 解析，
    将解析出的 scope 条件注入到对应的 AtomEffect 中。

    与 resolve_anaphoric_references_consuming 不同之处：
    - 输入为已解析的原子列表（而非原始文本）
    - 返回原子列表（附加 scope 条件），供调用者直接替换 amplification_atoms

    Args:
        amplification_atoms: 从 amplification_text 解析出的原子列表
        condition_text: condition_text 字段（作为 antecedent 搜索域）
        cost_text: cost_text 字段（作为 antecedent 搜索域）

    Returns:
        注入 scope 条件后的原子列表
    """
    # 委托给 resolve_anaphoric_references 获取 scope
    anaphoric_result = resolve_anaphoric_references(
        "", condition_text, cost_text
    )
    if anaphoric_result["consumed_count"] > 0:
        resolved_scope = anaphoric_result.get("resolved_scope", [])
        if resolved_scope:
            for atom in amplification_atoms:
                if resolved_scope not in atom.scopes_groups:
                    atom.scopes_groups.append(resolved_scope)
    return amplification_atoms
