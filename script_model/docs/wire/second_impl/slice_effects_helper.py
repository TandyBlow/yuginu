# -*- coding: utf-8 -*-
"""slice_effects_helper — 判定 `local x = f(...)` 里的 f 是否返回效果对象。

只凭源码判定，不查名单：
- `return Effect.CreateEffect(...)`；
- `local y=Effect.CreateEffect(...) ... return y`；
- `return OtherHelper(...)` → 转被调用者继续判定（限深 4 层，环引用靠占位阻断）。

判定不出来（定义找不到）返回 None，不猜。
"""
from . import lua_parse_stmt, slice_effects_ast as ast_mod, slice_factory


def returns_effect(path, value, loader, cache, index=None, depth=0):
    """`x = f(...)` 里 f 的定义是否返回效果对象（只凭源码判定）。

    判定方式：把 f 解析到定义（同脚本 → utility.lua → procedure.lua），看它的
    返回表达式里有没有 `Effect.CreateEffect(...)`。解析不到就不判（不猜）。
    """
    if not isinstance(value, dict) or value.get('kind') != 'call':
        return None
    callee = value.get('callee') or {}
    if callee.get('kind') == 'name':
        ref = callee.get('name') or ''
    elif callee.get('kind') == 'field':
        obj = callee.get('obj') or {}
        if obj.get('kind') != 'name':
            return None
        ref = f"{obj.get('name')}.{callee.get('name')}"
    else:
        return None
    key = (path, ref)
    if key in cache:
        return cache[key]
    cache[key] = None  # 递归防御：先占位，避免自引用/环引用无限下钻
    if index is not None:
        found = index.resolve(path, ref)
    else:
        definitions = slice_factory._definitions(lua_parse_stmt.parse(
            loader(path)))
        found = slice_factory.resolve(path, ref, loader, definitions)
    verdict = None
    if found is not None:
        verdict = _returns_effect(found['body'], found['where'], loader,
                                  cache, index, depth)
    cache[key] = verdict
    return verdict


def _returns_effect(body, where, loader, cache, index, depth):
    """函数体是否「返回一个效果对象」（三种源码形态）：

    - `return Effect.CreateEffect(...)`；
    - `local x=Effect.CreateEffect(...) ... return x`（工厂把效果存本地再返回）；
    - `return OtherHelper(...)`：包装型工厂，转到被调用者继续判定（限深 4 层，
      环引用靠 cache 占位阻断）。
    """
    created = set()
    for stmt in body:
        names, values = ast_mod._assigned(stmt)
        for name, value in zip(names, values):
            if ast_mod._is_create(value):
                created.add(name)
    for stmt in body:
        if stmt.get('kind') != 'return':
            continue
        for expr in stmt.get('exprs') or []:
            if isinstance(expr, dict) and expr.get('kind') == 'name' and                     expr.get('name') in created:
                return True
            calls = []
            ast_mod._calls(expr, calls)
            if any(ast_mod._is_create(call) for call in calls):
                return True
            if depth < 4 and isinstance(expr, dict) and                     expr.get('kind') == 'call':
                nested = returns_effect(where, expr, loader, cache,
                                        index, depth + 1)
                if nested:
                    return True
        return False
    return False


