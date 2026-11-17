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


def assignments(function_node):
    """→ [(名字, 行号, 右值)]，函数体内普通赋值 `x=...`（不是 `local`）。"""
    out = []

    def walk(node):
        if isinstance(node, list):
            for item in node:
                walk(item)
            return
        if not isinstance(node, dict):
            return
        if node.get('kind') == 'assign':
            values = node.get('values') or []
            for position, target in enumerate(node.get('targets') or []):
                if not isinstance(target, dict) or target.get('kind') != 'name':
                    continue
                rhs = values[position] if position < len(values) else                     (values[0] if len(values) == 1 else None)
                out.append((target.get('name'), node.get('line') or 0, rhs))
        for value in node.values():
            if isinstance(value, (dict, list)):
                walk(value)

    walk((function_node or {}).get('body'))
    return out


def _innermost_range(function_node, target_line):
    """包含使用点的最内层块范围（行号区间）；判断不出返回 None。"""
    best = None
    for _block, start, end in blocks((function_node or {}).get('body') or []):
        if not isinstance(end, int) or not end:
            continue
        if start <= target_line <= end:
            if best is None or end - start < best[1] - best[0]:
                best = (start, end)
    return best


_TREE_CACHE = {}


def _block_tree(node):
    """把函数体拆成「块树」：每个节点是一个语句列表 + 子块。"""
    tree = {'list': [], 'children': []}
    if isinstance(node, list):
        tree['list'] = node
    for item in (node if isinstance(node, list) else []):
        _collect(item, tree)
    return tree


def _collect(node, parent):
    if isinstance(node, list):
        if node and all(isinstance(entry, dict) for entry in node) and                 any('kind' in entry for entry in node):
            child = {'list': node, 'children': []}
            parent['children'].append(child)
            for item in node:
                _collect(item, child)
            return
        for item in node:
            _collect(item, parent)
        return
    if isinstance(node, dict):
        for value in node.values():
            if isinstance(value, (dict, list)):
                _collect(value, parent)


def _tree_of(function_node):
    key = id(function_node)
    cached = _TREE_CACHE.get(key)
    if cached is not None and cached[0] is function_node:
        return cached[1]
    tree = _block_tree((function_node or {}).get('body') or [])
    if len(_TREE_CACHE) > 512:
        _TREE_CACHE.clear()
    _TREE_CACHE[key] = (function_node, tree)
    return tree


def _span(tree):
    lines = [entry.get('line') for entry in tree['list']
             if isinstance(entry, dict) and isinstance(entry.get('line'), int)]
    deepest = _max_line(tree['list'])
    return (min(lines) if lines else 0, max(lines + [deepest]))


def _path(tree, target_line):
    """→ 从函数体到使用点所在块的节点链（由外到内）。"""
    for child in tree['children']:
        start, end = _span(child)
        if start and end and start <= target_line <= end:
            deeper = _path(child, target_line)
            if deeper is not None:
                return [tree] + deeper
    return [tree]


def _block_defs(statements):
    """该块**直接**语句里的定义 → [(名字, 行号, 右值)]（不递归进子块）。"""
    out = []
    for statement in statements:
        if not isinstance(statement, dict):
            continue
        kind = statement.get('kind')
        values = statement.get('values') or []
        line = statement.get('line') or 0
        if kind == 'local':
            for position, name in enumerate(statement.get('names') or []):
                rhs = values[position] if position < len(values) else                     (values[0] if len(values) == 1 else None)
                out.append((name, line, rhs))
        elif kind == 'assign':
            for position, target in enumerate(statement.get('targets') or []):
                if isinstance(target, dict) and target.get('kind') == 'name':
                    rhs = values[position] if position < len(values) else                         (values[0] if len(values) == 1 else None)
                    out.append((target.get('name'), line, rhs))
    return out


def binding(function_node, name, target_line):
    """使用点上 `name` 的最近一次绑定 → (行号, 右值) 或 None（证不出）。

    只按行号取最近声明不够，两个真实反例（审计复现）：

    - `local e=Group.CreateGroup(); if flag then e=Effect.CreateEffect() end;`
      `h=e:Clone()`：条件分支里那次赋值可能执行也可能不执行，`e` 可能还是 Group；
    - `if flag then local e=Effect.CreateEffect() end; h=e:Clone()`：
      那个 `local` 在块外不可见，`e` 根本不是它。

    所以：候选只取**与使用点同一条块链**上的直接语句；选定最近绑定后，若它与
    使用点之间、在任何**块链外**的块里还有同名定义，则值不确定 → None（未判）。
    """
    if name in params(function_node):
        return None
    tree = _tree_of(function_node)
    path = _path(tree, target_line)
    chosen = None
    for node in reversed(path):
        defs = [(line, rhs) for def_name, line, rhs in _block_defs(node['list'])
                if def_name == name and line and line < target_line]
        if not defs:
            continue
        best_line = max(line for line, _ in defs)
        best = [(line, rhs) for line, rhs in defs if line == best_line]
        if len(best) != 1:
            return None
        chosen = best[0]
        break
    if chosen is None:
        return None
    on_path = {id(node) for node in path}

    def shadowed_value(node):
        if id(node) not in on_path:
            for def_name, line, _rhs in _block_defs(node['list']):
                if def_name == name and line and chosen[0] < line < target_line:
                    return True
        return any(shadowed_value(child) for child in node['children'])

    if shadowed_value(tree):
        return None
    return chosen


def shadowed(function_node, name, target_line):
    """名字在使用点是否被参数或局部声明遮蔽（遮蔽后不是全局/库名）。"""
    return name in params(function_node) or \
        name in visible_locals(function_node, target_line)
