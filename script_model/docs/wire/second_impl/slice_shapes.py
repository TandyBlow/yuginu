# -*- coding: utf-8 -*-
"""slice_shapes — 独立提取「每个函数的语句序列形状」。

为什么单独做这一片：前面的切片只验了**关系**（位点内容、工厂返回、装配角色、效果
属性），没有验**控制流骨架**。骨架错了，关系对得再齐也不忠实：条件分支被并掉、
循环体被挪出、语句顺序被换，都会改变语义而关系切片看不见。

只记录形状（种类 + 结构计数），不记录常量拼写：
- 常量拼写差异（`0x1` vs `1`）是已知的表示差异，混进来会淹没结构差异；
- 形状口径：`LocalAssign/Assign` 记目标数与右值数，`CallStep` 记调用形态
  （方法调用/普通调用），`IfStep` 记分支数，`ForIn` 记循环变量数，
  `Return` 记返回值个数；其余只记种类。

独立实现只读源码，不读生产记录。
"""
from . import lua_parse_stmt

STATEMENT_KINDS = ('local', 'assign', 'call_stmt', 'if', 'while', 'repeat',
                   'for_num', 'for_in', 'do', 'return', 'break', 'goto',
                   'label', 'function_def', 'local_function')


def _call_form(expr):
    kind = (expr or {}).get('kind')
    if kind == 'invoke':
        return 'invoke'
    if kind == 'call':
        return 'call'
    if kind == 'paren':
        return 'paren'
    return str(kind)


def _branches(stmt):
    """(条件分支数, 是否有 else)：if/elseif 计条件分支，else 单独记。"""
    return (len(stmt.get('branches') or []), bool(stmt.get('orelse')))


def shape(stmt):
    """一条语句 → 形状元组；无法分类时返回 ('unsupported', 源码种类)。"""
    kind = stmt.get('kind')
    if kind == 'local':
        return ('LocalAssign', len(stmt.get('names') or []),
                len(stmt.get('values') or []))
    if kind == 'assign':
        return ('Assign', len(stmt.get('targets') or []),
                len(stmt.get('values') or []))
    if kind == 'call_stmt':
        return ('CallStep', _call_form(stmt.get('expr') or stmt.get('call')))
    if kind == 'return':
        return ('ReturnStep', len(stmt.get('exprs') or []))
    if kind == 'if':
        return ('IfStep',) + _branches(stmt)
    if kind == 'for_in':
        return ('ForInStep', len(stmt.get('names') or []))
    mapping = {'while': 'WhileStep', 'repeat': 'RepeatStep',
               'for_num': 'ForNumStep', 'do': 'DoStep', 'break': 'BreakStep',
               'goto': 'GotoStep', 'label': 'LabelStep',
               'function_def': 'FunctionDef', 'local_function': 'FunctionDef'}
    if kind in mapping:
        return (mapping[kind],)
    return ('unsupported', str(kind))


def _function_name(node):
    if node.get('kind') == 'local_function':
        return node.get('name') or ''
    target = node.get('name') or ''
    if not target:
        targets = node.get('targets') or []
        target = _text(targets[0]) if targets else ''
    return target


def _text(node):
    if not isinstance(node, dict):
        return ''
    if node.get('kind') == 'name':
        return node.get('name') or ''
    if node.get('kind') == 'field':
        return f"{_text(node.get('obj'))}.{node.get('name')}"
    return node.get('text') or ''


def top_shapes(src):
    """顶层语句形状序列：不属于任何函数的语句（声明、模块赋值、调用）。

    生产把**函数定义**单独放进 `functions` 索引，`top_body` 只留其余顶层语句；这里
    同样排除 `function ...` 定义与 `x=function(...)` 赋值，口径才可比。
    """
    out = []
    for stmt in lua_parse_stmt.parse(src):
        if stmt.get('kind') in ('function_def', 'local_function'):
            continue
        if stmt.get('kind') == 'assign':
            values = stmt.get('values') or []
            if len(values) == 1 and values[0].get('kind') in ('function',
                                                              'function_def'):
                continue
        out.append(shape(stmt))
    return out


def function_shapes(src):
    """顶层函数（含 `x.y=function` 写法）→ 语句形状列表。

    只取顶层函数：生产侧 `functions` 也是按顶层函数名建的索引；嵌套闭包属于外层
    语句的一部分，由外层形状覆盖。
    """
    out = {}
    for stmt in lua_parse_stmt.parse(src):
        name = None
        body = None
        if stmt.get('kind') in ('function_def', 'local_function'):
            name = _function_name(stmt)
            body = stmt.get('body') or []
        elif stmt.get('kind') == 'assign':
            values = stmt.get('values') or []
            if len(values) == 1 and values[0].get('kind') == 'function':
                name = _text((stmt.get('targets') or [{}])[0])
                body = values[0].get('body') or []
        if not name or body is None:
            continue
        out[name] = [shape(s) for s in body]
    return out
