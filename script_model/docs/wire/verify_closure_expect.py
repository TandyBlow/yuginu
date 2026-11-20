# -*- coding: utf-8 -*-
"""verify_closure_expect — 依赖/目标身份/处理器/生命周期的独立推导。

只用冻结合同 + V2 文档 + 冻结总账 + v8 原子；不复用生产构造器。
"""
from verify_closure_common import arg, body_of, handlername, try_resolve
from verify_closure_context import DOMAIN_PATH, doc_at, ledger_rows

ROLE_PARAM_KINDS = {'e': 'Effect', 'tp': 'Player', 'eg': 'Group',
                    'ep': 'Player', 'ev': 'Event', 're': 'Effect',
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


def _child_blocks(stmt):
    out = []
    for branch in stmt.get('branches') or []:
        out.append(branch.get('body') or {})
    if isinstance(stmt.get('body'), dict) and 'branches' not in stmt:
        out.append(stmt['body'])
    if isinstance(stmt.get('orelse'), dict):
        out.append(stmt['orelse'])
    return out


def _nested_write(stmts, start, end, var):
    """[start,end) 这些语句的子块里是否改写了 var（同一块内最近赋值不足证）。"""
    for stmt in stmts[start:end]:
        for block in _child_blocks(stmt):
            for sub, _ in walk_stmts(block.get('body') or [], ''):
                if sub.get('node') not in ('Assign', 'LocalAssign'):
                    continue
                for target in sub.get('targets') or []:
                    if isinstance(target, dict) and target.get('id') == var:
                        return True
    return False


def _block_chain(doc, use_ptr):
    """使用点所在语句链（外→内）：[(语句表, 语句下标, 语句表指针)]。"""
    tokens = [t for t in use_ptr.split('/') if t]
    cur, chain = doc, []
    try:
        for i, tok in enumerate(tokens):
            if isinstance(cur, list):
                if not tok.isdigit():
                    return chain
                idx = int(tok)
                if i and tokens[i - 1] == 'body':
                    chain.append((cur, idx, '/' + '/'.join(tokens[:i])))
                cur = cur[idx]
            else:
                if tok not in cur:
                    return chain
                cur = cur[tok]
    except (IndexError, KeyError, TypeError):
        return chain
    return chain


def _effect_shadowed(doc, use_ptr):
    fn = fn_of(use_ptr)
    fndef = (doc.get('functions') or {}).get(fn)
    if fndef is None:
        return True
    params = [p.get('name') if isinstance(p, dict) else p
              for p in fndef.get('params') or []]
    if 'Effect' in params:
        return True
    stack = [fndef.get('body')]
    while stack:
        node = stack.pop()
        if isinstance(node, dict):
            if node.get('node') == 'LocalAssign' and any(
                    isinstance(t, dict) and t.get('id') == 'Effect'
                    for t in node.get('targets') or []):
                return True
            stack.extend(v for v in node.values()
                         if isinstance(v, (dict, list)))
        elif isinstance(node, list):
            stack.extend(node)
    return False


def _proven(doc, use_ptr, value, depth):
    if depth > 4 or not isinstance(value, dict):
        return False
    if value.get('node') == 'Invoke':
        obj = value.get('obj') or {}
        if value.get('method') != 'Clone' or obj.get('node') != 'Name':
            return False
        return creation_ptr_at(doc, use_ptr + '/obj', obj.get('id'),
                               depth + 1) is not None
    if value.get('node') != 'Call':
        return False
    callee = value.get('callee') or {}
    obj = callee.get('obj') or {}
    name = (callee.get('name') or '').split('.')[-1]
    if obj.get('node') != 'Name' or obj.get('id') != 'Effect' or \
            _effect_shadowed(doc, use_ptr):
        return False
    if name in ('CreateEffect', 'GlobalEffect'):
        return True
    if name == 'Clone':
        first = arg(value, 0)
        return isinstance(first, dict) and first.get('node') == 'Name' and \
            creation_ptr_at(doc, use_ptr + '/args/0', first.get('id'),
                            depth + 1) is not None
    return False


def assignment_at(doc, use_ptr, var):
    """使用点处 var 的最近词法可见赋值 → (stmt_ptr, value) 或 None。"""
    if not var or not use_ptr.startswith('/functions/'):
        return None
    for stmts, index, prefix in reversed(_block_chain(doc, use_ptr)):
        for i in range(min(index + 1, len(stmts)) - 1, -1, -1):
            stmt = stmts[i]
            if stmt.get('node') != 'LocalAssign' or var not in [
                    t.get('id') for t in stmt.get('targets') or []
                    if isinstance(t, dict)]:
                continue
            values = stmt.get('values') or []
            if not values or _nested_write(stmts, i + 1, index, var):
                return None
            return f'{prefix}/{i}', values[0]
    return None


def creation_ptr_at(doc, use_ptr, var, depth=0):
    """使用点处 var 的最近词法可见且已证明的效果创建点；证不出→None。"""
    if depth > 4:
        return None
    hit = assignment_at(doc, use_ptr, var)
    if hit is None:
        return None
    stmt_ptr, value = hit
    if not _proven(doc, stmt_ptr + '/values/0', value, depth):
        return None
    return stmt_ptr + '/values/0'


LIBS = ('script/utility.lua', 'script/procedure.lua',
        'script/constant.lua')


def _shadowed(doc, use_ptr, name):
    fn = fn_of(use_ptr)
    fndef = (doc.get('functions') or {}).get(fn)
    if fndef is None:
        return True
    params = [p.get('name') if isinstance(p, dict) else p
              for p in fndef.get('params') or []]
    if name in params:
        return True
    stack = [fndef.get('body')]
    while stack:
        node = stack.pop()
        if isinstance(node, dict):
            if node.get('node') == 'LocalAssign' and any(
                    isinstance(t, dict) and t.get('id') == name
                    for t in node.get('targets') or []):
                return True
            stack.extend(v for v in node.values()
                         if isinstance(v, (dict, list)))
        elif isinstance(node, list):
            stack.extend(node)
    return False


def _utility_returns(name, depth=0, seen=None):
    if depth > 4:
        return None
    seen = set(seen or ())
    if name in seen:
        return None
    seen.add(name)
    for lib_path in LIBS:
        doc = doc_at(lib_path)
        funcs = doc.get('functions') or {}
        actual = 'Auxiliary.' + name if 'Auxiliary.' + name in funcs else name
        fndef = funcs.get(actual)
        if fndef is None:
            continue
        created = []
        prefix = f'/functions/{actual}/body/body'
        for stmt, ptr in walk_stmts(fndef.get('body', {}).get('body', []),
                                    prefix):
            if stmt.get('node') != 'ReturnStep':
                continue
            values = stmt.get('values') or []
            if not values:
                continue
            value = values[0]
            if value.get('node') == 'Lit' and value.get('value') in (None,
                                                                     False):
                continue
            if value.get('node') == 'Name':
                creation = creation_ptr_at(doc, ptr, value.get('id'))
                if creation is None:
                    return None
                created.append(f'{lib_path}#{creation}')
            elif value.get('node') == 'Call':
                callee = value.get('callee') or {}
                sub = (callee.get('name') or '').split('.')[-1]
                obj = callee.get('obj') or {}
                if not sub:
                    return None
                if obj and not (obj.get('node') == 'Name'
                                and obj.get('id') in ('aux', 'Auxiliary')):
                    return None
                if _shadowed(doc, ptr, obj.get('id') if obj else sub):
                    return None
                sub_created = _utility_returns(sub, depth + 1, seen)
                if sub_created is None:
                    return None
                created.append(sub_created)
            else:
                return None
        if created and len(set(created)) == 1:
            return created[0]
    return None


def library_creation_at(doc, use_ptr, var):
    """卡内调用返回公共库创建的效果对象 → (call_ptr, lib_ptr) 或 None。

    右值是 `e1:Clone()` 且 e1 来自库时也按同一规则取库创建点。
    """
    hit = assignment_at(doc, use_ptr, var)
    if hit is None:
        return None
    stmt_ptr, value = hit
    creation = stmt_ptr + '/values/0'
    if not isinstance(value, dict):
        return None
    got = None
    if value.get('node') == 'Call':
        got = value
    if got is None:
        got = _lib_call_value(doc, creation, value)
        if got is None:
            return None
    callee = got.get('callee') or {}
    name = (callee.get('name') or '').split('.')[-1]
    obj = callee.get('obj') or {}
    if not name:
        return None
    if obj and not (obj.get('node') == 'Name'
                    and obj.get('id') in ('aux', 'Auxiliary')):
        return None
    check = obj.get('id') if obj else name
    if _shadowed(doc, creation, check):
        return None
    found = _utility_returns(name)
    if found is None:
        return None
    return creation, found


def _lib_call_value(doc, use_ptr, value, depth=0):
    """Clone 源 / 直接库调用 → 库调用值；不是则 None。"""
    if depth > 4 or not isinstance(value, dict):
        return None
    if value.get('node') == 'Invoke' and value.get('method') == 'Clone':
        obj = value.get('obj') or {}
        if obj.get('node') != 'Name':
            return None
        hit = assignment_at(doc, use_ptr, obj.get('id'))
        if hit is None:
            return None
        return _lib_call_value(doc, hit[0] + '/values/0', hit[1], depth + 1)
    callee = value.get('callee') or {}
    obj = callee.get('obj') or {}
    name = (callee.get('name') or '').split('.')[-1]
    if value.get('node') == 'Call' and name == 'Clone' \
            and obj.get('node') == 'Name' and obj.get('id') == 'Effect':
        args = value.get('args') or []
        if not args or args[0].get('node') != 'Name':
            return None
        hit = assignment_at(doc, use_ptr, args[0].get('id'))
        if hit is None:
            return None
        return _lib_call_value(doc, hit[0] + '/values/0', hit[1], depth + 1)
    return value if name else None


def _value_at(doc, ptr):
    if not ptr.endswith('/values/0'):
        return None
    stmt_ptr = ptr[:-len('/values/0')]
    for stmts, index, prefix in reversed(_block_chain(doc, ptr)):
        if f'{prefix}/{index}' == stmt_ptr:
            stmt = stmts[index]
            values = stmt.get('values') or []
            return values[0] if values else None
    return None


def library_creation_via_clone(doc, call_ptr):
    """`e2=e1:Clone()` 且 e1 是库返回效果 → (Clone 指针, 库创建点)。"""
    value = _value_at(doc, call_ptr)
    if not isinstance(value, dict):
        return None
    got = _lib_call_value(doc, call_ptr, value)
    if got is None:
        return None
    callee = got.get('callee') or {}
    name = (callee.get('name') or '').split('.')[-1]
    obj = callee.get('obj') or {}
    if not name or (obj and obj.get('id') not in ('aux', 'Auxiliary')):
        return None
    found = _utility_returns(name)
    if found is None:
        return None
    return call_ptr, found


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
