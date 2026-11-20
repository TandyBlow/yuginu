# -*- coding: utf-8 -*-
"""correspondence_binding — 按 V2 指针做词法可见性判定（不按行号近似）。

- 语句指针 `<block>/body/<i>`：块 = 去掉 `/body/<i>`；序号 = i。
- 调用语句 `<block>/body/<i>/expr`：同上。
- `local`/赋值声明 `<block>/body/<j>/values/<slot>`：块与序号同上。

可见性：声明块 == 调用块 → `j < i`；声明块是调用块的祖先 → 要求声明语句在
「包含调用块的那条语句」之前（`j < k`）。
"""


def stmt_pos(ptr):
    """最近一层 `<block>/body/<i>` → (block, i)；形态不符返回 (None, None)。"""
    parts = (ptr or '').split('/')
    for index in range(len(parts) - 2, 0, -1):
        if parts[index] == 'body' and parts[index + 1].isdigit():
            return '/'.join(parts[:index]), int(parts[index + 1])
    return None, None


def value_pos(ptr):
    """声明值 `<block>/body/<j>/values/<slot>` → (block, j)。"""
    return stmt_pos(ptr)


def visible(decl_block, decl_index, call_block, call_index):
    if decl_block is None or call_block is None:
        return False
    if decl_block == call_block:
        return decl_index < call_index
    prefix = decl_block + '/'
    if call_block.startswith(prefix):
        rest = call_block[len(prefix):].split('/')
        if len(rest) >= 2 and rest[0] == 'body' and rest[1].isdigit():
            return decl_index < int(rest[1])
    return False


def unique_binding(defs, function, name, call_ptr):
    """→ (绑定记录, None) 或 (None, 原因)。原因 ∈ none/ambiguous/position。"""
    call_block, call_index = stmt_pos(call_ptr)
    if call_block is None:
        return None, 'position'
    found = []
    for item in defs.get((function, name), []):
        if item.get('value_ptr') is None:
            return None, 'ambiguous'
        block, index = value_pos(item['value_ptr'])
        if visible(block, index, call_block, call_index):
            found.append(item)
    if not found:
        return None, 'none'
    if len(found) > 1:
        return None, 'ambiguous'
    return found[0], None
