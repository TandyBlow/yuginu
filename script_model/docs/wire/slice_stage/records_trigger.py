# -*- coding: utf-8 -*-
"""records_trigger — 触发码记录的内容对账（含跨语句收集 `SetType`）。

记录说：这条语句把效果码设成什么、该效果是什么类型。前者在本语句上就能比；后者常常
在**前面**的语句上（`e1:SetType(...)` 先写、`e1:SetCode(...)` 后写），所以要在同一
效果变量上按源码行号收集：

1. 由语句的接收者名字（`e2`）找到本函数里绑定它的那条 `local e2=…`，记下它的行号；
2. 在本函数内收集所有「接收者同名、行号在该绑定之后、目标语句之前」的 `SetType(...)`
   实参；
3. 记录声称的 `effect_type` 必须出现在这些实参之一的组合表达式里。

拿不到唯一边界（找不到绑定、有多处绑定、收集为空）就记 `effect_type_unchecked`，不猜。
"""
from . import records_attr, records_content


def _receiver(node):
    if not isinstance(node, dict) or node.get('kind') != 'invoke':
        return None
    obj = node.get('obj') or {}
    return obj.get('name') if obj.get('kind') == 'name' else None


def _binding_line(function_node, receiver, target_line=None):
    """绑定 `receiver` 的语句行号 → (行号, 依据)。

    同名变量可能被多处绑定（不同分支各写一次 `local e1=…`）。先找唯一绑定；不唯一时
    取「目标语句之前最近的一次」——这是 Lua 里同名局部变量遮蔽的读法，并在结果里注明
    依据，供复核。"""
    lines = []

    def walk(node):
        if not isinstance(node, dict):
            return
        if node.get('kind') == 'local':
            if (node.get('names') or []) == [receiver]:
                lines.append(node.get('line') or 0)
        for value in node.values():
            if isinstance(value, dict):
                walk(value)
            elif isinstance(value, list):
                for item in value:
                    walk(item)

    walk(function_node)
    unique = sorted({line for line in lines if line})
    if len(unique) == 1:
        return unique[0], 'unique'
    if target_line:
        preceding = [line for line in unique if line <= target_line]
        if preceding:
            return max(preceding), 'nearest_preceding'
    return None, None


def _next_binding_line(function_node, receiver, after_line):
    """同一接收者在下一次 `local receiver=…` 的行号（无则 None）。"""
    lines = []

    def walk(node):
        if not isinstance(node, dict):
            return
        if node.get('kind') == 'local' and \
                (node.get('names') or []) == [receiver]:
            lines.append(node.get('line') or 0)
        for value in node.values():
            if isinstance(value, dict):
                walk(value)
            elif isinstance(value, list):
                for item in value:
                    walk(item)

    walk(function_node)
    later = [line for line in lines if line and line > after_line]
    return min(later) if later else None


def _set_type_lines(function_node, receiver):
    """本函数里 `receiver:SetType(...)` 的 (行号, 实参文本列表) 列表。"""
    found = []

    def walk(node):
        if not isinstance(node, dict):
            return
        if node.get('kind') == 'invoke' and node.get('method') == 'SetType' and \
                _receiver(node) == receiver:
            args = [(arg.get('text') or '') for arg in node.get('args') or []]
            found.append((node.get('line') or 0, args))
            return
        for value in node.values():
            if isinstance(value, dict):
                walk(value)
            elif isinstance(value, list):
                for item in value:
                    walk(item)

    walk(function_node)
    return found


def check_trigger(path, record, index):
    payload = (record.get('representations') or [{}])[0].get('payload') or {}
    ptr = (record.get('evidence') or {}).get('source_ptr') or ''
    row = {'path': path, 'id': record.get('id'), 'obligation': 'O-TRIGGER',
           'ptr': ptr}
    node, reason = records_content._locate(ptr, index)
    if node is None:
        row['status'] = reason
        return row
    calls = records_content.calls_in(node)
    set_code = [call for call in calls if call['endpoint'].endswith('SetCode')]
    row['source_endpoints'] = [call['endpoint'] for call in calls]
    if not set_code:
        row['status'] = 'code_call_missing'
        return row
    claimed = payload.get('code')
    actual = set_code[0]['args'][0] if set_code[0]['args'] else None
    row['claimed_code'] = claimed
    row['source_code'] = actual
    if claimed is not None and actual is not None and \
            records_attr._same_literal(actual, claimed) is False:
        row['status'] = 'code_differs'
        return row
    claimed_type = payload.get('effect_type')
    row['claimed_effect_type'] = claimed_type
    if not claimed_type:
        row['status'] = 'agrees'
        return row
    parts = ptr.lstrip('/').split('/')
    function_node = index['functions'].get(parts[1]) if len(parts) > 1 else None
    receiver = _receiver(node)
    row['receiver'] = receiver
    if function_node is None or receiver is None:
        row['status'] = 'effect_type_unchecked'
        row['reason'] = 'no_receiver_or_function'
        return row
    target_line = node.get('line') or 0
    start_line, basis = _binding_line(function_node, receiver, target_line)
    row['binding_line'] = start_line
    row['binding_basis'] = basis
    row['target_line'] = target_line
    if start_line is None:
        row['status'] = 'effect_type_unchecked'
        row['reason'] = 'binding_ambiguous_or_missing'
        return row
    end_line = _next_binding_line(function_node, receiver, start_line)
    collected = [(line, args) for line, args in
                 _set_type_lines(function_node, receiver)
                 if start_line <= line and (end_line is None or
                                            line < end_line)]
    row['set_type_lines'] = [line for line, _ in collected]
    if not collected:
        row['status'] = 'effect_type_unchecked'
        row['reason'] = 'no_set_type_between_binding_and_target'
        return row
    row['source_types'] = [arg for _, args in collected for arg in args]
    if any(claimed_type in arg for arg in row['source_types']):
        row['status'] = 'agrees'
    else:
        row['status'] = 'effect_type_differs'
    return row
