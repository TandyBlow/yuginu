# -*- coding: utf-8 -*-
"""closure_handler_bind — 形参→默认赋值/调用实参绑定与函数定义解析。"""
import hashlib

from . import closure_fidelity, closure_v2
from .closure_identity import handler_ref

OMEGA = set()
DOMAIN_FNS = set()
CALLER_ROWS = {}
_SHA = {}


def bind(omega, domain_fns, rows):
    global OMEGA, DOMAIN_FNS, CALLER_ROWS
    OMEGA = set(omega)
    DOMAIN_FNS = set(domain_fns)
    CALLER_ROWS = rows


def script_sha(path):
    if path not in _SHA:
        src = closure_fidelity.read_zip_lua(path)
        _SHA[path] = hashlib.sha256(src.encode('utf-8')).hexdigest()
    return _SHA[path]


def body_keys(path, fn):
    prefix = f'{path}#/functions/{fn}/'
    return sorted(k for k in OMEGA if k.startswith(prefix))


def definition(path, name):
    doc = closure_v2.doc(path)
    fndef = (doc or {}).get('functions', {}).get(name)
    if fndef is None:
        return None
    return {'path': path, 'function': name,
            'script_sha256': script_sha(path),
            'params': fndef.get('params', [])}


def resolve(row, ref):
    """函数引用 → 定义；同文件优先，其次库命名空间（utility.lua）。"""
    if not ref:
        return None
    same = definition(row['path'], ref)
    if same is not None:
        return same
    if ref.startswith('Auxiliary.'):
        return definition('script/utility.lua', ref)
    if ref.startswith('aux.'):
        canonical = 'Auxiliary.' + ref.split('.', 1)[1]
        return definition('script/utility.lua', canonical)
    return None


def _callers(fn_name):
    short = fn_name.split('.')[-1]
    out = []
    for (path, ptr), other in CALLER_ROWS.items():
        callee = other.get('callee') or {}
        if callee.get('method') != short:
            continue
        if callee.get('receiver_lexical') not in ('aux', 'Auxiliary'):
            continue
        out.append((path, ptr, other))
    return out


def _walk(stmts, prefix):
    """递归遍历语句块，产出 (stmt, ptr)。"""
    for i, stmt in enumerate(stmts):
        ptr = f'{prefix}/{i}'
        yield stmt, ptr
        for j, branch in enumerate(stmt.get('branches') or []):
            inner = (branch.get('body') or {}).get('body', [])
            yield from _walk(inner, f'{ptr}/branches/{j}/body/body')
        if isinstance(stmt.get('orelse'), dict):
            yield from _walk(stmt['orelse'].get('body', []),
                             f'{ptr}/orelse/body')
        if isinstance(stmt.get('body'), dict) and 'branches' not in stmt:
            yield from _walk(stmt['body'].get('body', []),
                             f'{ptr}/body/body')


def param_binding(row, fn_name, param, index):
    """形参 → (函数引用|None, 绑定点键, ABI 绑定注记|None)。"""
    refs, keys, notes = [], [], []
    doc = closure_v2.doc(row['path'])
    body = doc['functions'][fn_name].get('body', {}).get('body', [])
    for stmt, ptr in _walk(body, f"/functions/{fn_name}/body/body"):
        if stmt.get('node') not in ('Assign', 'LocalAssign'):
            continue
        targets = [t.get('id') for t in stmt.get('targets', [])]
        values = stmt.get('values', [])
        if param in targets and values:
            ref = handler_ref(values[0])
            if ref:
                refs.append(ref)
                keys.append(f"{row['path']}#{ptr}#O-REPR-STRUCT")
    for path, ptr, other in _callers(fn_name):
        node = closure_v2.try_node(path, ptr)
        args = node.get('args') if isinstance(node, dict) else None
        if not args or len(args) <= index:
            continue
        ref = handler_ref(args[index])
        if ref:
            refs.append(ref)
            keys.append(f'{path}#{ptr}#O-REPR-STRUCT')
        notes.append(f'ABI {param}={value_note(args[index])}@{path}#{ptr}'
                     f'/args/{index}')
    uniq = sorted(set(refs))
    return (uniq[0] if len(uniq) == 1 else None, sorted(set(keys)),
            ';'.join(sorted(notes)) or None)


def value_note(node):
    kind = (node or {}).get('node')
    if kind == 'Lit':
        value = node.get('value')
        if isinstance(value, bool):
            return 'true' if value else 'false'
        return 'nil' if value is None else str(value)
    if kind == 'ConstRef':
        return node.get('name')
    if kind == 'Name':
        return node.get('id')
    return 'expr'
