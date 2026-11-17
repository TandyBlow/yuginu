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


def _nested_writes(stmts, start, end, var):
    """[start, end] 这些语句的**子块**里是否有对 var 的赋值。

    `local e=Effect.CreateEffect(); if f then e=Group.CreateGroup() end;`
    之后再 `e:Clone()`：这条 `if` 可能改了 e 的值，同块内的最近赋值就不足以
    证明身份。命中即返回 True，由调用方记「证不出」。

    上界是**使用语句之前**（`end = head - 1`），不能包含使用语句自己的子块：
    `local g=Duel.SelectMatchingCard(...); if g:GetCount()>0 then g=g:Select(...) end`
    里，条件求值时分支体还没执行，把它算成「可能已改」会白白丢掉一条可证的记录。
    """
    for index in range(start, min(end + 1, len(stmts))):
        for _suffix, block in _blocks(stmts[index]):
            for stmt, _ptr in walk(block.get('body') or [], ''):
                if stmt.get('node') not in ('Assign', 'LocalAssign'):
                    continue
                for target in stmt.get('targets') or []:
                    if isinstance(target, dict) and target.get('id') == var:
                        return True
    return False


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
    if not here:
        return None
    hit_index = here[-1][0]
    if head is not None and _nested_writes(stmts, hit_index + 1,
                                           head - 1, var):
        return None
    return here[-1]


def block_prefix(ptr):
    """语句/表达式指针 → 它所在的**块**前缀（Lua 词法块嵌套的指针写法）。

    `/functions/f/body/body/3/branches/0/body/body/1/values/0`
    → `/functions/f/body/body/3/branches/0/body/body`
    """
    tokens = [token for token in (ptr or '').split('/') if token]
    cut = 0
    for index, token in enumerate(tokens):
        if token == 'branches' and index + 3 < len(tokens)                 and tokens[index + 1].isdigit()                 and tokens[index + 2] == 'body' and tokens[index + 3] == 'body':
            cut = index + 4
        elif token in ('body', 'orelse') and index + 1 < len(tokens)                 and tokens[index + 1] == 'body' and (index == 0 or
                                                     tokens[index - 1] != 'branches'):
            cut = index + 2
    return '/' + '/'.join(tokens[:cut]) if cut else None


def visible_at(creation_ptr, use_ptr):
    """创建点在使用点上是否**词法可见**（同块，或在它的祖先块里）。

    V2 指针的层级就是 Lua 的词法块嵌套：创建点的块前缀必须是使用点指针的前缀。
    同层兄弟块（`if` 的另一分支、循环体之外）不算可见——按行号取「最近创建」
    会把别的分支里的 `local e1=Effect.CreateEffect()` 借给本分支的 `e1:SetCode(...)`。
    """
    block = block_prefix(creation_ptr)
    if not block or not use_ptr:
        return False
    return use_ptr == block or use_ptr.startswith(block + '/')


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


EFFECT_NAMESPACE = 'Effect'


def _namespace_shadowed(path, use_ptr, name=EFFECT_NAMESPACE):
    """函数内是否把 `Effect` 声明成了参数或局部变量。

    遮蔽后 `Effect.CreateEffect(...)` 可能完全是别的对象；证明不出就不认领。
    认不出函数语境时同样按「已遮蔽」处理（保守，宁可少认领）。
    """
    fn = use_ptr.split('/')[2] if use_ptr.startswith('/functions/') else None
    fndef = ((closure_v2.doc(path) or {}).get('functions') or {}).get(fn)
    if fndef is None:
        return True
    for param in fndef.get('params') or []:
        if (param.get('name') if isinstance(param, dict) else param) == name:
            return True
    stack = [fndef.get('body')]
    while stack:
        node = stack.pop()
        if isinstance(node, dict):
            if node.get('node') == 'LocalAssign':
                for target in node.get('targets') or []:
                    if isinstance(target, dict) and target.get('id') == name:
                        return True
            stack.extend(value for value in node.values()
                         if isinstance(value, (dict, list)))
        elif isinstance(node, list):
            stack.extend(node)
    return False


def _proven_local(path, use_ptr, name, depth):
    if not name or depth > 4:
        return False
    hit = assignment(path, use_ptr, name)
    if hit is None:
        return False
    ptr, value = hit
    return proven_creation(path, ptr, value, name, depth + 1)


def proven_creation(path, use_ptr, value, var=None, depth=0):
    """源码能否证明 `value` 新建了一个**效果对象**。

    形态相同不代表身份相同——`Group.CreateGroup()` 也能 `:Clone()`，
    `Unrelated.CreateEffect()` 也叫 CreateEffect。所以要求：

    - `Effect.CreateEffect(...)`：接收者是未遮蔽的 `Effect` 命名空间；
    - `Effect.Clone(x)`：同上，且 `x` 本身已证明是效果对象；
    - `x:Clone()`：`x` 在同一函数里、使用点之前的最近绑定已证明是效果对象；
    - 其它形态（裸 `CreateEffect(...)`、`f():Clone()`、索引接收者）→ 证不出。

    False 表示「不能证明」，调用方必须记未判或缺口，不得据此认领记录。
    """
    form = closure_v2.creation_form(value)
    if form is None:
        return False
    callee = value.get('callee') or {}
    if form == 'static':
        obj = callee.get('obj') or {}
        if not obj:
            return False            # 裸 `CreateEffect(...)`：没有命名空间证据
        if obj.get('node') != 'Name' or obj.get('id') != EFFECT_NAMESPACE:
            return False
        if _namespace_shadowed(path, use_ptr):
            return False
        if (callee.get('name') or '').split('.')[-1] in ('CreateEffect',
                                                         'GlobalEffect'):
            return True
        args = value.get('args') or [{}]
        if args[0].get('node') != 'Name':
            return False
        return _proven_local(path, use_ptr, args[0].get('id'), depth)
    obj = value.get('obj') or {}
    if obj.get('node') != 'Name':
        return False
    return _proven_local(path, use_ptr, obj.get('id'), depth)


def creation_ptr(path, use_ptr, var):
    """作用域感知的创建点 ptr；只有证明是效果对象时才返回。"""
    hit = assignment(path, use_ptr, var)
    if hit is None:
        return None
    ptr, value = hit
    if not proven_creation(path, ptr, value, var):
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
    """函数内 var 唯一赋值且为创建调用（CreateEffect/Clone）时返回其 ptr。"""
    doc = closure_v2.doc(path) or {}
    fndef = doc.get('functions', {}).get(fn)
    if fndef is None:
        return None
    hits = _all_assignments(fndef.get('body', {}).get('body', []),
                            f'/functions/{fn}/body/body', var, [])
    if len(hits) != 1:
        return None
    ptr, value = hits[0][1], hits[0][2]
    if not proven_creation(path, ptr, value, var):
        return None
    return f'{ptr}/values/0'
