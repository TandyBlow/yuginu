# -*- coding: utf-8 -*-
"""slice_effects_ast — 效果切片用的独立 AST 辅助（遍历/取值/创建点判定）。

与 slice_effects 同一口径，拆出只为单一职责与行数上限；不含效果认定逻辑。
"""
from . import lua_parse_stmt


def _target_text(node):
    if not isinstance(node, dict):
        return ''
    if node.get('kind') == 'name':
        return node.get('name') or ''
    if node.get('kind') == 'field':
        return f"{_target_text(node.get('obj'))}.{node.get('name')}"
    return ''


def _walk(node, out, scope):
    """收集 (作用域, 语句/节点) 对；作用域为所在函数的短名，顶层为 None。"""
    if isinstance(node, list):
        for item in node:
            _walk(item, out, scope)
        return
    if not isinstance(node, dict):
        return
    kind = node.get('kind')
    if kind in ('function_def', 'local_function'):
        name = (node.get('name') or '').split('.')[-1]
        for stmt in node.get('body') or []:
            _walk(stmt, out, name)
        return
    if kind == 'assign':
        values = node.get('values') or []
        if values and values[0].get('kind') == 'function':
            name = _target_text(node.get('targets', [{}])[0]).split('.')[-1]
            for stmt in values[0].get('body') or []:
                _walk(stmt, out, name)
            return
    out.append((scope, node))
    for key, value in node.items():
        if key in ('text', 'targets', 'values'):
            continue
        if isinstance(value, dict) and value.get('kind') not in (
                'call', 'invoke', 'function'):
            _walk(value, out, scope)
        elif isinstance(value, list):
            _walk(value, out, scope)


def _assigned(stmt):
    """语句的 (赋值目标名列表, 右值列表)；local 与 assign 两种写法。"""
    kind = stmt.get('kind')
    if kind == 'local':
        return list(stmt.get('names') or []), list(stmt.get('values') or [])
    if kind == 'assign':
        return ([_target_text(t) for t in stmt.get('targets') or []],
                list(stmt.get('values') or []))
    return [], []


def _calls(node, out):
    if isinstance(node, list):
        for item in node:
            _calls(item, out)
        return
    if not isinstance(node, dict):
        return
    if node.get('kind') in ('call', 'invoke'):
        out.append(node)
    for key, value in node.items():
        if key != 'text':
            _calls(value, out)


def _is_create(value):
    if not isinstance(value, dict) or value.get('kind') != 'call':
        return False
    callee = value.get('callee') or {}
    obj = callee.get('obj') or {}
    return (callee.get('kind') == 'field' and obj.get('kind') == 'name' and
            obj.get('name') == 'Effect' and
            callee.get('name') == 'CreateEffect')


def _clone_of(value):
    if isinstance(value, dict) and value.get('kind') == 'invoke' and \
            value.get('method') == 'Clone':
        obj = value.get('obj') or {}
        return obj.get('name') if obj.get('kind') == 'name' else None
    return None


def _call_text(value):
    return (value.get('text') or '') if isinstance(value, dict) else ''


