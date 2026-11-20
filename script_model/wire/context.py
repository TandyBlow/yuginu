# -*- coding: utf-8 -*-
"""wire.context — 效果上下文：直接源码引用归属（不是效果实例归属）。

handlers 键 → fn/<函数名> 的机械映射；Clone 继承、匿名回调、别名与动态
绑定不在证明范围内。effects: [] 只表示「未解析到直接引用」，
不等于 helper——消费方见 schema_notes。
"""


def effect_refs(script):
    """函数名 → [{effect_index, role}]（effects 列表序 + 角色字典序，确定性）。"""
    refs = {}
    for i, effect in enumerate(script.get("effects") or []):
        handlers = effect.get("handlers") or {}
        for role in sorted(handlers):
            ref = handlers[role]
            if isinstance(ref, str) and ref.startswith("fn/"):
                refs.setdefault(ref[3:], []).append(
                    {"effect_index": i, "role": role})
    return refs


def annotate(record, refs):
    """就地补 effects / effect_context_status 两个原子字段。"""
    direct = refs.get(record.get("function") or "", [])
    record["effects"] = direct
    record["effect_context_status"] = \
        "direct_reference" if direct else "no_direct_reference"
    return record
