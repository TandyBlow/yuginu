# -*- coding: utf-8 -*-
"""closure_fidelity_v2 — V2 树 → 结构规范形，与 Lua 清单逐函数全等对账。"""
import hashlib
import json

from .closure_fidelity import lua_inventory


def v2_lit(value):
    if value is None:
        return ['nil']
    if isinstance(value, bool):
        return ['bool', value]
    if isinstance(value, (int, float)):
        return ['num', str(value)]
    return ['str', value]


def v2_expr(node):
    kind = node.get('node')
    if kind == 'Name':
        return ['name', node.get('id')]
    if kind == 'ConstRef':
        return ['const', node.get('name')]
    if kind == 'Lit':
        return v2_lit(node.get('value'))
    if kind == 'BinOp':
        return ['bin', node['op'], v2_expr(node['lhs']), v2_expr(node['rhs'])]
    if kind == 'UnOp':
        return ['un', node['op'], v2_expr(node['operand'])]
    if kind == 'Paren':
        return ['paren', v2_expr(node['expr'])]
    if kind == 'Field':
        return ['field', v2_expr(node['obj']), node.get('name')]
    if kind in ('DynIndex', 'Index'):
        return ['index', v2_expr(node['obj']), v2_expr(node['key'])]
    if kind == 'Invoke':
        return ['method', v2_expr(node['obj']), node.get('method'),
                [v2_expr(a) for a in node.get('args', [])]]
    if kind == 'Call':
        return ['call', v2_expr(node['callee']),
                [v2_expr(a) for a in node.get('args', [])]]
    if kind == 'TableLit':
        return ['table', [v2_field(e) for e in node.get('entries', [])]]
    if kind == 'Vararg':
        return ['vararg']
    raise ValueError(f'unsupported expr {kind}')


def v2_field(entry):
    if entry.get('key') is not None:
        return ['kv', v2_expr(entry['key']), v2_expr(entry['value'])]
    return ['pos', v2_expr(entry['value'])]


def v2_block(block):
    if not isinstance(block, dict):
        return []
    return [v2_stmt(s) for s in block.get('body', [])]


def v2_stmt(stmt):
    kind = stmt.get('node')
    if kind == 'LocalAssign':
        return ['local', [t.get('id') for t in stmt.get('targets', [])],
                [v2_expr(v) for v in stmt.get('values', [])]]
    if kind == 'Assign':
        return ['assign', [v2_expr(t) for t in stmt.get('targets', [])],
                [v2_expr(v) for v in stmt.get('values', [])]]
    if kind == 'CallStep':
        return ['callstmt', v2_expr(stmt['expr'])]
    if kind == 'IfStep':
        return ['if', [[v2_expr(b['cond']), v2_block(b.get('body'))]
                       for b in stmt.get('branches', [])],
                v2_block(stmt['orelse']) if isinstance(
                    stmt.get('orelse'), dict) else None]
    if kind == 'ForInStep':
        return ['forin', list(stmt.get('targets', [])),
                [v2_expr(e) for e in stmt.get('iter_exprs', [])],
                v2_block(stmt.get('body'))]
    if kind == 'ReturnStep':
        return ['return', [v2_expr(v) for v in stmt.get('values', [])]]
    raise ValueError(f'unsupported stmt {kind}')


def v2_function(fndef):
    return {'params': list(fndef.get('params', [])),
            'varargs': bool(fndef.get('varargs')),
            'body': v2_block(fndef.get('body'))}


def inv_hash(inv):
    return hashlib.sha256(json.dumps(inv, ensure_ascii=False, sort_keys=True)
                          .encode('utf-8')).hexdigest()


def report(lua_src, doc, scope_names):
    lua = lua_inventory(lua_src, scope_names)
    v2, total = {}, 0
    for name in scope_names:
        fndef = (doc.get('functions') or {}).get(name)
        if fndef is None:
            return None
        try:
            v2[name] = v2_function(fndef)
        except (KeyError, ValueError):
            return None
        total += len(v2[name]['body'])
    for name in scope_names:
        if lua.get(name) is None or lua[name] != v2[name]:
            return None
    return {'lua_inventory_sha256': inv_hash(lua),
            'v2_inventory_sha256': inv_hash(v2),
            'correspondences': total,
            'mismatches': 0}
