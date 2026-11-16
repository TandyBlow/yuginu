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


STATEMENT_KINDS = ('local', 'assign', 'call_stmt', 'if', 'while', 'repeat',
                   'for_num', 'for_in', 'do', 'return', 'break', 'goto',
                   'label', 'function_def', 'local_function')


def _walk(node, out, scope):
    """收集 (作用域, 语句) 对：只收**语句**节点，表达式节点不当语句。

    作用域：命名函数用其短名；匿名函数体用「父作用域/闭包所在变量名」，这样闭包里
    创建的效果不会被静默丢在外层，也不会与外层同名变量混淆。
    """
    if isinstance(node, list):
        for item in node:
            _walk(item, out, scope)
        return
    if not isinstance(node, dict):
        return
    kind = node.get('kind')
    if kind == 'function_def':
        name = (node.get('name') or '').split('.')[-1]
        for stmt in node.get('body') or []:
            _walk(stmt, out, name)
        return
    if kind == 'local_function':
        for stmt in node.get('body') or []:
            _walk(stmt, out, node.get('name') or '')
        return
    if kind in ('assign', 'local'):
        names, values = _assigned(node)
        if len(values) == 1 and values[0].get('kind') in (
                'function', 'function_def'):
            inner = f'{scope}/{names[0] if names else "closure"}'
            for stmt in values[0].get('body') or []:
                _walk(stmt, out, inner)
            return
    if kind in STATEMENT_KINDS:
        out.append((scope, node))
    for key, value in node.items():
        if key in ('text', 'targets', 'values'):
            continue
        if isinstance(value, (dict, list)):
            _walk(value, out, scope)


def _assigned(stmt):
    """语句的 (赋值目标名列表, 右值列表)；local 与 assign 两种写法。"""
    kind = stmt.get('kind')
    if kind == 'local':
        return list(stmt.get('names') or []), list(stmt.get('values') or [])
    if kind == 'assign':
        # 赋值目标在解析结果里可能是节点（`a.b=` / `a[b]=`）也可能是裸名字字符串；
        # 字符串直接用，节点再取文本，避免把裸名字静默变成空串。
        targets = []
        for target in stmt.get('targets') or []:
            targets.append(target if isinstance(target, str)
                           else _target_text(target))
        return targets, list(stmt.get('values') or [])
    return [], []


def _calls(node, out, enter_functions=False):
    """收集调用节点。

    `enter_functions=False`（默认）不进入嵌套函数体：块级遍历已经会把这些函数体
    里的语句单独走一遍，这里再下钻就会把同一个调用数两次。
    """
    if isinstance(node, list):
        for item in node:
            _calls(item, out, enter_functions)
        return
    if not isinstance(node, dict):
        return
    kind = node.get('kind')
    if not enter_functions and kind in ('function', 'function_def',
                                        'local_function'):
        return
    if kind in ('call', 'invoke'):
        out.append(node)
    for key, value in node.items():
        if key != 'text':
            _calls(value, out, enter_functions)


def _is_create(value):
    """`Effect.CreateEffect(...)` 或 `Effect.Clone(x)`（后者是静态克隆写法）。"""
    if not isinstance(value, dict) or value.get('kind') != 'call':
        return False
    callee = value.get('callee') or {}
    obj = callee.get('obj') or {}
    return (callee.get('kind') == 'field' and obj.get('kind') == 'name' and
            obj.get('name') == 'Effect' and
            callee.get('name') in ('CreateEffect', 'Clone'))


def _clone_of(value):
    if isinstance(value, dict) and value.get('kind') == 'invoke' and \
            value.get('method') == 'Clone':
        obj = value.get('obj') or {}
        return obj.get('name') if obj.get('kind') == 'name' else None
    return None


def _call_text(value):
    return (value.get('text') or '') if isinstance(value, dict) else ''


