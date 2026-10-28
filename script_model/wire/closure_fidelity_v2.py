# -*- coding: utf-8 -*-
"""closure_fidelity_v2 — V2 树展平记号与逐函数对账（保真报告）。"""
import hashlib
import json

from .closure_fidelity import lua_inventory

def v2_tokens(node):
    kind = node.get('node')
    if kind == 'Name':
        return [('name', node.get('id'))]
    if kind == 'ConstRef':
        return [('const', node.get('name'))]
    if kind == 'Lit':
        v = node.get('value')
        norm = {True: 'true', False: 'false', None: 'nil'}
        if isinstance(v, bool) or v is None:
            return [('lit', norm[v])]
        return [('num', str(v))]
    if kind == 'BinOp':
        return v2_tokens(node['lhs']) + [('op', node['op'])] + \
            v2_tokens(node['rhs'])
    if kind in ('Field', 'DynIndex', 'Index'):
        obj = node['obj']
        out = [('ns', obj['id'])] if obj.get('node') == 'Name' \
            else v2_tokens(obj)
        key = node.get('name') or (node.get('key') or {}).get('id')
        return out + [('field' if kind == 'Field' else 'name', key)]
    if kind == 'Invoke':
        return v2_tokens(node['obj']) + [('call', node['method'])] + \
            [t for a in node.get('args', []) for t in v2_tokens(a)]
    if kind == 'Call':
        callee = node['callee']
        if callee.get('node') == 'Field':
            obj = callee['obj']
            out = [('ns', obj['id'])] if obj.get('node') == 'Name' \
                else v2_tokens(obj)
        else:
            out = []
        return out + [('call', callee.get('name') or callee.get('id'))] + \
            [t for a in node.get('args', []) for t in v2_tokens(a)]
    if kind in ('TableLit', 'Vararg', 'TableEntry'):
        return []
    return [('tok', f'?{kind}')]


def v2_statement(stmt):
    kind = stmt.get('node')
    if kind == 'CallStep':
        return [('CallStep', v2_tokens(stmt['expr']))]
    if kind in ('LocalAssign', 'Assign'):
        out = [t for t in stmt.get('targets', []) for t in v2_tokens(t)]
        meta = [x.get('id') for x in stmt.get('targets', [])
                if isinstance(x, dict) and x.get('node') == 'Name']
        return [(kind, out + [t for v in stmt.get('values', [])
                              for t in v2_tokens(v)], meta)]
    if kind == 'ReturnStep':
        return [(kind, [t for v in stmt.get('values', [])
                        for t in v2_tokens(v)])]
    if kind == 'ForInStep':
        out = [('name', t) for t in stmt.get('targets', [])]
        return [(kind, out + [t for e in stmt.get('iter_exprs', [])
                              for t in v2_tokens(e)])]
    return [(kind, v2_tokens(stmt))]


def v2_inventory(doc, names):
    out = {}
    for name, fndef in doc['functions'].items():
        if name not in names:
            continue
        stmts = []

        def walk(block):
            for stmt in block.get('body', []):
                if stmt.get('node') == 'IfStep':
                    for br in stmt.get('branches', []) or []:
                        stmts.append(('IfStep',
                                      v2_tokens(br.get('cond', {}))))
                        walk(br.get('body', {}))
                    if isinstance(stmt.get('orelse'), dict):
                        walk(stmt['orelse'])
                    continue
                stmts.extend(v2_statement(stmt))
        walk(fndef.get('body', {}))
        out[name] = stmts
    return out


def inv_hash(inv):
    return hashlib.sha256(json.dumps(inv, ensure_ascii=False, sort_keys=True)
                          .encode('utf-8')).hexdigest()


def report(lua_src, doc, scope_names):
    lua = lua_inventory(lua_src, scope_names)
    v2 = v2_inventory(doc, scope_names)
    for fn in scope_names:
        if fn not in lua or fn not in v2:
            return None
        if [s[0] for s in lua[fn]] != [s[0] for s in v2[fn]]:
            return None
        if [s[1] for s in lua[fn]] != [s[1] for s in v2[fn]]:
            return None
        lua_lhs = [(s[2] if len(s) > 2 else None) for s in lua[fn]]
        v2_lhs = [(s[2] if len(s) > 2 else None) for s in v2[fn]]
        if lua_lhs != v2_lhs:
            return None
    return {'lua_inventory_sha256': inv_hash(lua),
            'v2_inventory_sha256': inv_hash(v2),
            'correspondences': sum(len(v) for v in v2.values()),
            'mismatches': 0}
