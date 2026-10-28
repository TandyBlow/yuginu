# -*- coding: utf-8 -*-
"""verify_closure_expect — 依赖/目标身份/处理器/生命周期的独立推导。

只用冻结合同 + V2 文档 + 冻结总账 + v8 原子；不复用生产构造器。
"""
from verify_closure_common import arg, body_of, handlername, try_resolve
from verify_closure_context import DOMAIN_PATH, doc_at, ledger_rows

ROLE_PARAM_KINDS = {'e': 'Effect', 'tp': 'Player', 'eg': 'Group',
                    'ep': 'Event', 'ev': 'Event', 're': 'Effect',
                    'r': 'Event', 'rp': 'Player', 'chk': 'Int'}
WIRING = ('SetCondition', 'SetCost', 'SetTarget', 'SetOperation', 'SetValue',
          'SetReplaceCode', 'SetDeclareCost')
CARD = 'Card'


def fn_of(ptr):
    return ptr.split('/')[2] if ptr.startswith('/functions/') else None


def row_of(record):
    path, ptr = record['id'].split('#')[0], record['id'].split('#')[1]
    return path, ptr, ledger_rows().get((path, ptr))


def walk_stmts(stmts, prefix):
    for i, stmt in enumerate(stmts):
        ptr = f'{prefix}/{i}'
        yield stmt, ptr
        for j, branch in enumerate(stmt.get('branches') or []):
            inner = (branch.get('body') or {}).get('body', [])
            yield from walk_stmts(inner, f'{ptr}/branches/{j}/body/body')
        if isinstance(stmt.get('orelse'), dict):
            yield from walk_stmts(stmt['orelse'].get('body', []),
                                  f'{ptr}/orelse/body')
        if isinstance(stmt.get('body'), dict) and 'branches' not in stmt:
            yield from walk_stmts(stmt['body'].get('body', []),
                                  f'{ptr}/body/body')


def creation_ptr(doc, fn, var):
    for stmt, ptr in walk_stmts(body_of(doc, fn), f'/functions/{fn}/body/body'):
        if stmt.get('node') != 'LocalAssign':
            continue
        if var not in [t.get('id') for t in stmt.get('targets', [])]:
            continue
        values = stmt.get('values') or []
        if values and (values[0].get('callee') or {}).get('name') == \
                'CreateEffect':
            return ptr + '/values/0'
    return None


def query_binding(doc, fn, var):
    for stmt, ptr in walk_stmts(body_of(doc, fn), f'/functions/{fn}/body/body'):
        if stmt.get('node') != 'LocalAssign':
            continue
        if var not in [t.get('id') for t in stmt.get('targets', [])]:
            continue
        values = stmt.get('values') or []
        callee = (values[0].get('callee') or {}) if values else {}
        if callee.get('name') in ('SelectMatchingCard', 'GetMatchingGroup'):
            return ptr + '/values/0'
    return None


def wiring_ptr(doc, fn, short):
    for stmt, ptr in walk_stmts(body_of(doc, fn), f'/functions/{fn}/body/body'):
        expr = stmt.get('expr') if isinstance(stmt, dict) else None
        if not isinstance(expr, dict) or expr.get('method') not in WIRING:
            continue
        ref = handlername(arg(expr, 0)) or ''
        if ref.split('.')[-1] == short:
            return ptr + '/expr'
    return None


def resolve_def(path, ref):
    if not ref:
        return None
    for base in (path, DOMAIN_PATH):
        fndef = (doc_at(base) or {}).get('functions', {}).get(ref)
        if fndef is not None:
            return {'path': base, 'function': ref,
                    'script_sha256': contract_sha(base),
                    'params': list(fndef.get('params', []))}
    return None


def contract_sha(path):
    from verify_closure_context import sha_of
    return sha_of(path)


def callers(fn_name):
    short = fn_name.split('.')[-1]
    out = []
    for (path, ptr), row in ledger_rows().items():
        callee = row.get('callee') or {}
        if callee.get('method') != short:
            continue
        node = try_resolve(doc_at(path), ptr)
        if isinstance(node, dict) and node.get('args'):
            out.append((path, ptr, node))
    return out


def _note(node):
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


def param_binding(path, fn_name, param, index):
    """形参 → (函数引用集合, 绑定点键集, ABI 注记)。独立重推。"""
    doc = doc_at(path)
    refs, keys, notes = set(), set(), set()
    for stmt, ptr in walk_stmts(body_of(doc, fn_name),
                                f'/functions/{fn_name}/body/body'):
        if stmt.get('node') not in ('Assign', 'LocalAssign'):
            continue
        if param not in [t.get('id') for t in stmt.get('targets', [])]:
            continue
        values = stmt.get('values') or []
        ref = handlername(values[0]) if values else None
        if ref:
            refs.add(ref)
            keys.add(f'{path}#{ptr}#O-REPR-STRUCT')
    for cpath, cptr, node in callers(fn_name):
        args = node.get('args') or []
        if len(args) <= index:
            continue
        ref = handlername(args[index])
        if ref:
            refs.add(ref)
            keys.add(f'{cpath}#{cptr}#O-REPR-STRUCT')
        notes.add(f'ABI {param}={_note(args[index])}@{cpath}#{cptr}'
                  f'/args/{index}')
    return refs, keys, ';'.join(sorted(notes)) or None


def expected_identity(record):
    path, ptr, row = row_of(record)
    fn = fn_of(ptr)
    if fn is None and ptr.startswith('/effects/'):
        from verify_closure_expect_more import _effect_context
        got = _effect_context(record)
        fn = got[0] if got else None
    elif fn is None and row is not None:
        fn = row.get('function')
    return {'path': path, 'function': fn, 'script_sha256': contract_sha(path)}
