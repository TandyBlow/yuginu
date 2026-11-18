# -*- coding: utf-8 -*-
"""closure_lifecycle_lib — 公共库返回效果对象的创建点解析（Q-§7 A/B/D）。

只认：卡内赋值右值是 `aux.X(...)`／`Auxiliary.X(...)`／`X(...)`，且公共库中
同名函数的**每个带值 return** 都返回同一个已证明由 `Effect.CreateEffect`
创建的局部；否则不认领。库函数自己装配/注册该效果的，记录可指向库内语句（B）；
`e1:Clone()` 的源是库返回效果时，创建点仍是 Clone，库创建点记其来源（D）。
"""
from .closure_rules import SET_ROLE
from . import closure_scope, closure_v2

LIBS = ('script/utility.lua', 'script/procedure.lua',
        'script/constant.lua')
DECL_METHODS = {m for m, r in SET_ROLE.items()
                if r.startswith(('effect_', 'handler_'))}
_RETURNS_CACHE = {}
_LIFECYCLE_CACHE = {}


def _shadowed(path, use_ptr, name):
    fn = use_ptr.split('/')[2] if use_ptr.startswith('/functions/') else None
    fndef = (closure_v2.doc(path).get('functions') or {}).get(fn)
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


def _returns_creation(name, depth=0, seen=None):
    """跨三个公共库找同名函数；每个带值 return 都返回同一已证明创建。"""
    top = depth == 0 and not seen
    if top and name in _RETURNS_CACHE:
        return _RETURNS_CACHE[name]
    result = _returns_creation_uncached(name, depth, seen)
    if top:
        _RETURNS_CACHE[name] = result
    return result


def _returns_creation_uncached(name, depth, seen):
    if depth > 4:
        return None
    seen = set(seen or ())
    if name in seen:
        return None
    seen.add(name)
    for lib_path in LIBS:
        doc = closure_v2.doc(lib_path) or {}
        funcs = doc.get('functions') or {}
        actual = 'Auxiliary.' + name if 'Auxiliary.' + name in funcs else name
        fndef = funcs.get(actual)
        if fndef is None:
            continue
        created = []
        prefix = f'/functions/{actual}/body/body'
        for stmt, ptr in closure_scope.walk(
                fndef.get('body', {}).get('body', []), prefix):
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
                creation = closure_scope.creation_ptr(lib_path, ptr,
                                                      value.get('id'))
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
                if _shadowed(lib_path, ptr, obj.get('id') if obj else sub):
                    return None
                sub_created = _returns_creation(sub, depth + 1, seen)
                if sub_created is None:
                    return None
                created.append(sub_created)
            else:
                return None
        if created and len(set(created)) == 1:
            return created[0]
    return None


def _from_value(path, use_ptr, call_ptr, value):
    if not isinstance(value, dict) or value.get('node') != 'Call':
        return None
    callee = value.get('callee') or {}
    name = (callee.get('name') or '').split('.')[-1]
    obj = callee.get('obj') or {}
    if not name:
        return None
    if obj and not (obj.get('node') == 'Name'
                    and obj.get('id') in ('aux', 'Auxiliary')):
        return None
    check = obj.get('id') if obj else name
    if _shadowed(path, use_ptr, check):
        return None
    found = _returns_creation(name)
    if found is None:
        return None
    return call_ptr, found


def library_creation(path, use_ptr, var):
    """卡内 var 的赋值是库调用/库效果 Clone → (call_ptr, lib_ptr)。"""
    hit = closure_scope.assignment(path, use_ptr, var)
    if hit is None:
        return None
    stmt_ptr, value = hit
    creation = f'{stmt_ptr}/values/0'
    got = _from_value(path, use_ptr, creation, value)
    if got:
        return got
    return _value_library_creation(path, creation, creation, value)


def library_creation_at(path, call_ptr):
    """`/effects` 行：给定卡内调用表达式指针，证明库函数返回创建。"""
    node = closure_v2.try_node(path, call_ptr)
    if not isinstance(node, dict):
        return None
    if not call_ptr.endswith('/values/0'):
        return None
    return _from_value(path, call_ptr, call_ptr, node)


def _value_library_creation(path, use_ptr, call_ptr, value, depth=0):
    """赋值右值是 Clone 时，沿被克隆变量的绑定找库返回创建点。"""
    if depth > 4 or not isinstance(value, dict):
        return None
    if value.get('node') == 'Invoke' and value.get('method') == 'Clone':
        obj = value.get('obj') or {}
        if obj.get('node') != 'Name':
            return None
        hit = closure_scope.assignment(path, use_ptr, obj.get('id'))
        if hit is None:
            return None
        stmt_ptr, src = hit
        got = _from_value(path, use_ptr, call_ptr, src)
        if got:
            return got
        return _value_library_creation(path, f'{stmt_ptr}/values/0',
                                       call_ptr, src, depth + 1)
    callee = value.get('callee') or {}
    obj = callee.get('obj') or {}
    name = (callee.get('name') or '').split('.')[-1]
    if value.get('node') == 'Call' and name == 'Clone' \
            and obj.get('node') == 'Name' and obj.get('id') == 'Effect':
        args = value.get('args') or []
        if not args or args[0].get('node') != 'Name':
            return None
        hit = closure_scope.assignment(path, use_ptr, args[0].get('id'))
        if hit is None:
            return None
        stmt_ptr, src = hit
        got = _from_value(path, use_ptr, call_ptr, src)
        if got:
            return got
        return _value_library_creation(path, f'{stmt_ptr}/values/0',
                                       call_ptr, src, depth + 1)
    return _from_value(path, use_ptr, call_ptr, value)


def library_creation_via_clone(path, call_ptr):
    """`/effects` 行：`e2=e1:Clone()` 且 e1 是库返回效果 → 库创建点。"""
    node = closure_v2.try_node(path, call_ptr)
    if not isinstance(node, dict) or not call_ptr.endswith('/values/0'):
        return None
    return _value_library_creation(path, call_ptr, call_ptr, node)


def library_lifecycle(lib_ref):
    """库返回创建点所在库函数内的装配/注册（同一绑定）。

    `lib_ref` = `<lib path>#<creation ptr>`。返回 `{var, assembly, registration}`
    （指针用总账的 `/expr` 形式）；库内没有装配/注册时对应为空。
    """
    if lib_ref in _LIFECYCLE_CACHE:
        return _LIFECYCLE_CACHE[lib_ref]
    result = None
    lib_path, sep, ptr = lib_ref.partition('#')
    if sep and lib_path in LIBS and ptr.endswith('/values/0'):
        fn = ptr.split('/')[2] if ptr.startswith('/functions/') else None
        fndef = ((closure_v2.doc(lib_path) or {}).get('functions')
                 or {}).get(fn)
        if fndef is not None:
            stmt_ptr = ptr[:-len('/values/0')]
            body = fndef.get('body', {}).get('body', [])
            prefix = f'/functions/{fn}/body/body'
            var = None
            for stmt, sptr in closure_scope.walk(body, prefix):
                if sptr == stmt_ptr and stmt.get('node') == 'LocalAssign':
                    targets = stmt.get('targets') or []
                    if targets and isinstance(targets[0], dict):
                        var = targets[0].get('id')
            if var:
                assembly, registration = [], None
                for stmt, sptr in closure_scope.walk(body, prefix):
                    expr = (stmt.get('expr')
                            if stmt.get('node') == 'CallStep' else None)
                    if not isinstance(expr, dict) \
                            or expr.get('node') != 'Invoke':
                        continue
                    method = expr.get('method')
                    args = expr.get('args') or []
                    obj = expr.get('obj') or {}
                    if method in DECL_METHODS:
                        if obj.get('node') != 'Name' \
                                or obj.get('id') != var:
                            continue
                    elif method == 'RegisterEffect':
                        if not args or args[0].get('node') != 'Name' \
                                or args[0].get('id') != var:
                            continue
                    else:
                        continue
                    hit = closure_scope.assignment(lib_path, sptr, var)
                    if not hit or hit[0] != stmt_ptr:
                        continue
                    if method in DECL_METHODS:
                        assembly.append(f'{lib_path}#{sptr}/expr')
                    else:
                        registration = f'{sptr}/expr'
                result = {'path': lib_path, 'function': fn, 'var': var,
                          'assembly': sorted(assembly),
                          'registration': registration}
    _LIFECYCLE_CACHE[lib_ref] = result
    return result
