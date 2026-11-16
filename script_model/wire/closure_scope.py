# -*- coding: utf-8 -*-
"""closure_scope — 作用域感知的赋值解析（嵌套块里的创建点/绑定）。

`closure_v2.creation_ptr` 只看函数体顶层语句；Lua 里 `local e1=...` 写在
`if`/`while` 块内同样创建对象。这里沿使用点所在的块链解析：内层块优先，
只在同一块内取「使用点之前」的赋值，避免跨块同名变量串线。

只做解析，不产生记录；调用方决定用它做什么。
"""
from . import closure_v2

BLOCK_KEYS = ('body', 'orelse')


def walk(stmts, prefix):
    """递归遍历语句块 → (stmt, ptr)（与 handler 绑定同一遍历口径）。"""
    for i, stmt in enumerate(stmts):
        ptr = f'{prefix}/{i}'
        yield stmt, ptr
        for suffix, block in _blocks(stmt):
            yield from walk(block.get('body', []), f'{ptr}/{suffix}')


def _blocks(stmt):
    """语句直接包含的子块：[('branches', j, body), ('body',), ('orelse',)]。"""
    out = []
    for j, branch in enumerate(stmt.get('branches') or []):
        out.append((f'branches/{j}/body/body', branch.get('body') or {}))
    if isinstance(stmt.get('body'), dict) and 'branches' not in stmt:
        out.append(('body/body', stmt['body']))
    if isinstance(stmt.get('orelse'), dict):
        out.append(('orelse/body', stmt['orelse']))
    return out


def _scan_block(stmts, prefix, var, limit=None):
    """块内 var 的赋值：返回 [(index, ptr, value)]（按出现顺序）。"""
    found = []
    for i, stmt in enumerate(stmts):
        if limit is not None and i >= limit:
            break
        if stmt.get('node') not in ('Assign', 'LocalAssign'):
            continue
        targets = [t.get('id') for t in stmt.get('targets', [])
                   if isinstance(t, dict)]
        values = stmt.get('values', [])
        if var in targets and values:
            found.append((i, f'{prefix}/{i}', values[0]))
    return found


def _resolve(stmts, prefix, tokens, var):
    """沿 tokens 下降到使用点所在的块；内层块命中优先。"""
    head = int(tokens[0]) if tokens and tokens[0].isdigit() else None
    here = _scan_block(stmts, prefix, var,
                       limit=(head + 1 if head is not None else None))
    inner = None
    if head is not None and head < len(stmts):
        rest = tokens[1:]
        for suffix, block in _blocks(stmts[head]):
            if rest[:len(suffix.split('/'))] != suffix.split('/'):
                continue
            inner = _resolve(block.get('body', []),
                             f'{prefix}/{head}/{suffix}',
                             rest[len(suffix.split('/')):], var)
            break
    if inner is not None:
        return inner
    return here[-1] if here else None


def assignment(path, use_ptr, var):
    """使用点可见的 var 赋值 → (ptr, value) 或 None。"""
    ctx = closure_v2.fn_ctx(path, use_ptr)
    if ctx is None or not var:
        return None
    prefix = f"/functions/{ctx['name']}/body/body"
    tail = use_ptr.split('/body/body', 1)
    if len(tail) < 2:
        return None
    tokens = [t for t in tail[1].split('/') if t]
    hit = _resolve(ctx['def'].get('body', {}).get('body', []), prefix, tokens,
                   var)
    if hit is None:
        return None
    return hit[1], hit[2]


def creation_ptr(path, use_ptr, var):
    """作用域感知的 `var = Effect.CreateEffect(...)` 创建点 ptr。"""
    hit = assignment(path, use_ptr, var)
    if hit is None:
        return None
    ptr, value = hit
    if (value.get('callee') or {}).get('name') != 'CreateEffect':
        return None
    return f'{ptr}/values/0'


def _all_assignments(stmts, prefix, var, out):
    out.extend(_scan_block(stmts, prefix, var))
    for i, stmt in enumerate(stmts):
        for suffix, block in _blocks(stmt):
            _all_assignments(block.get('body', []), f'{prefix}/{i}/{suffix}',
                             var, out)
    return out


def creation_ptr_unique(path, fn, var):
    """函数内 var 唯一赋值且为 CreateEffect 时返回其 ptr（否则 None）。"""
    doc = closure_v2.doc(path) or {}
    fndef = doc.get('functions', {}).get(fn)
    if fndef is None:
        return None
    hits = _all_assignments(fndef.get('body', {}).get('body', []),
                            f'/functions/{fn}/body/body', var, [])
    if len(hits) != 1:
        return None
    ptr, value = hits[0][1], hits[0][2]
    if (value.get('callee') or {}).get('name') != 'CreateEffect':
        return None
    return f'{ptr}/values/0'
