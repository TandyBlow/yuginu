# -*- coding: utf-8 -*-
"""closure_lifecycle_lib — 公共库返回效果对象的创建点解析（Q-§7 A）。

只认：卡内赋值右值是 `aux.X(...)`／`Auxiliary.X(...)`／`X(...)`，且 utility.lua
中同名函数的**每个带值 return** 都返回同一个已证明由 `Effect.CreateEffect`
创建的局部；否则不认领。
"""
from . import closure_scope, closure_v2

LIBS = ('script/utility.lua', 'script/procedure.lua',
        'script/constant.lua')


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
    """卡内 var 的赋值是库调用且库函数返回已证明创建 → (call_ptr, lib_ptr)。"""
    hit = closure_scope.assignment(path, use_ptr, var)
    if hit is None:
        return None
    stmt_ptr, value = hit
    return _from_value(path, use_ptr, f'{stmt_ptr}/values/0', value)


def library_creation_at(path, call_ptr):
    """`/effects` 行：给定卡内调用表达式指针，证明库函数返回创建。"""
    node = closure_v2.try_node(path, call_ptr)
    if not isinstance(node, dict):
        return None
    if not call_ptr.endswith('/values/0'):
        return None
    return _from_value(path, call_ptr, call_ptr, node)
