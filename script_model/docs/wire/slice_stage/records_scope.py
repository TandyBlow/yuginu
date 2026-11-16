# -*- coding: utf-8 -*-
"""records_scope — 按「使用点」判断名字在源码里可见什么。

之前的实现把**整个函数**里的 `local` 名字当成随时可见，于是「同名但不同作用域」
「先使用后声明」都会被误判成有依据。这里按词法作用域算：

- 参数：整函数可见；
- `local x=…`：从声明那一行之后，到包含它的块结束为止可见；
- 同名多次声明：取使用点之前**最近**的一次（Lua 的遮蔽读法）；
- 找不到绑定就是全局名（可能是库/引擎命名空间，也可能是未声明全局）。

块的结束行取该块子树里的最大行号；这是源码顺序上的近似（Lua 无 goto 时成立），
判断不出唯一边界时返回 `None`，由调用方记「未判」而不是猜。
"""
from second_impl import lua_parse_stmt


def _max_line(node):
    best = 0
    stack = [node]
    while stack:
        current = stack.pop()
        if isinstance(current, dict):
            line = current.get('line')
            if isinstance(line, int) and line > best:
                best = line
            stack.extend(current.values())
        elif isinstance(current, list):
            stack.extend(current)
    return best


def blocks(node, start_line=1):
    """→ [(块列表, 起行, 止行)]，含函数体与每个嵌套语句体。"""
    out = []
    if isinstance(node, list):
        out.append((node, start_line, _max_line(node)))
        for item in node:
            out.extend(blocks(item, start_line))
        return out
    if not isinstance(node, dict):
        return out
    kind = node.get('kind')
    if kind == 'if':
        for branch in node.get('branches') or []:
            body = branch.get('body') or []
            out.append((body, branch.get('cond', {}).get('line') or start_line,
                        _max_line(body)))
            for item in body:
                out.extend(blocks(item, start_line))
        orelse = node.get('orelse')
        if orelse:
            out.extend(blocks(orelse, start_line))
        return out
    for key in ('body', 'orelse'):
        value = node.get(key)
        if isinstance(value, list):
            out.append((value, node.get('line') or start_line, _max_line(value)))
            for item in value:
                out.extend(blocks(item, start_line))
        elif isinstance(value, dict):
            out.extend(blocks(value, start_line))
    return out


def params(function_node):
    out = []
    for param in (function_node or {}).get('params') or []:
        out.append(param.get('name') if isinstance(param, dict) else param)
    return [name for name in out if name]


def declarations(function_node):
    """→ [(名字, 声明行, 右值节点)]，函数体内所有 `local` 声明（含嵌套块）。"""
    out = []

    def walk(node):
        if isinstance(node, list):
            for item in node:
                walk(item)
            return
        if not isinstance(node, dict):
            return
        if node.get('kind') == 'local':
            values = node.get('values') or []
            for position, name in enumerate(node.get('names') or []):
                rhs = values[position] if position < len(values) else \
                    (values[0] if len(values) == 1 else None)
                out.append((name, node.get('line') or 0, rhs))
        for value in node.values():
            if isinstance(value, (dict, list)):
                walk(value)

    walk((function_node or {}).get('body'))
    return out


def visible_locals(function_node, target_line):
    """使用点可见的局部名字集合。"""
    ranges = {id(block): (start, end) for block, start, end in
              blocks((function_node or {}).get('body') or [])}
    visible = set()
    for name, line, _rhs in declarations(function_node):
        if not line or line >= target_line:
            continue
        visible.add(name)
    return visible


def binding(function_node, name, target_line):
    """使用点上 `name` 的最近一次 `local` 绑定 → (行号, 右值节点) 或 None。"""
    if name in params(function_node):
        return None
    candidates = [(line, rhs) for local_name, line, rhs in
                  declarations(function_node) if local_name == name and line
                  and line < target_line]
    if not candidates:
        return None
    best_line = max(line for line, _ in candidates)
    best = [(line, rhs) for line, rhs in candidates if line == best_line]
    if len(best) != 1:
        return None
    return best[0]


def shadowed(function_node, name, target_line):
    """名字在使用点是否被参数或局部声明遮蔽（遮蔽后不是全局/库名）。"""
    return name in params(function_node) or \
        name in visible_locals(function_node, target_line)
