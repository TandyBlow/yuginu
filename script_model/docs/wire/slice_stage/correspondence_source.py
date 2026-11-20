# -*- coding: utf-8 -*-
"""correspondence_source — 切片 S 的源码侧独立事实（不读账本/交付/生产代码）。

切片 S 只覆盖一种语法形态：**具名函数声明体顶层、接收者为简单名字的冒号调用语句**
（`recv:method(args)` 作为 `CallStep`）。映射规则（来自已收口子稿）：
函数根 `P-3` 三式 → `/functions/<声明名>`；语句序号 `P-4` → `/body/body/<i>`；
调用作语句 → `/expr`。本模块只产源码事实与预期位置，不做对应判定。
"""
import re
from collections import Counter

from second_impl import lua_parse_stmt

FUNCTION_KINDS = ('function_def', 'local_function')
SIMPLE_BODY_KINDS = frozenset({'local', 'assign', 'call_stmt', 'return'})
ANCHOR_NODE = {'local': 'LocalAssign', 'assign': 'Assign', 'return': 'ReturnStep'}
CONST_DEF = re.compile(r'^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=', re.M)


def constant_names(constant_source):
    """constant.lua 中被赋值的名字 → 常量集合（引擎常量库，独立于生产实现）。"""
    return frozenset(CONST_DEF.findall(constant_source))


def _number(text):
    try:
        return int(text, 0)
    except ValueError:
        return float(text)


def _string_value(text):
    """Lua 引号串 → 内容；含转义或长字符串未建模时返回 None（保持未判）。"""
    if len(text) >= 2 and text[0] in ('"', "'") and text[-1] == text[0]:
        body = text[1:-1]
        return None if '\\' in body else body
    return None


def classify_arg(node, consts):
    """源码实参 → 合同 dep_record.args 的预期值。`value_kind=None` 表示本片不判。"""
    kind = node.get('kind')
    if kind == 'number':
        return {'value_kind': 'lit', 'literal': _number(node['value'])}
    if kind == 'literal' and node['value'] in ('true', 'false'):
        return {'value_kind': 'lit', 'literal': node['value'] == 'true'}
    if kind == 'literal' and node['value'] == 'nil':
        return {'value_kind': 'lit', 'literal': None}
    if kind == 'literal':
        return {'value_kind': None, 'literal': None,
                'unjudged': 'unexpected_literal'}
    if kind == 'string':
        value = _string_value(node.get('text') or '')
        if value is None:
            return {'value_kind': None, 'literal': None,
                    'unjudged': 'string_unparsed'}
        return {'value_kind': 'lit', 'literal': value}
    if kind == 'name':
        is_const = node['name'] in consts
        return {'value_kind': 'const_ref' if is_const else 'name',
                'literal': node['name']}
    return {'value_kind': 'expr', 'literal': None}


def _nested_function_names(node, out):
    """收集非顶层的函数声明名（判断 /functions/<名> 是否可能被嵌套定义占用）。"""
    if isinstance(node, list):
        for item in node:
            _nested_function_names(item, out)
        return
    if not isinstance(node, dict):
        return
    if node.get('kind') in FUNCTION_KINDS and node.get('name'):
        out.add(node['name'])
    elif node.get('kind') == 'function' and node.get('name'):
        out.add(node['name'])
    for key, value in node.items():
        if key != 'text':
            _nested_function_names(value, out)


def function_blocks(src):
    """顶层具名函数 → [{name, line, in_scope, reason, body, ambiguous}]。"""
    body = lua_parse_stmt.parse(src)
    tops = [s for s in body if s.get('kind') in FUNCTION_KINDS]
    counts = Counter(item['name'] for item in tops)
    nested = set()
    for item in body:
        if item.get('kind') not in FUNCTION_KINDS:
            _nested_function_names(item, nested)
    blocks = []
    for item in tops:
        kinds = [s.get('kind') for s in item.get('body') or []]
        name = item['name']
        reason = None
        if counts[name] > 1:
            reason = 'duplicate_function_name'
        elif name in nested:
            reason = 'name_collides_with_nested_function'
        elif set(kinds) - SIMPLE_BODY_KINDS:
            reason = 'unsupported_statement:' + ','.join(
                sorted(set(kinds) - SIMPLE_BODY_KINDS))
        blocks.append({'name': name, 'line': item.get('line'),
                       'ambiguous': counts[name] > 1,
                       'in_scope': reason is None, 'reason': reason,
                       'body': item.get('body') or []})
    return {'blocks': blocks, 'nested_names': nested,
            'top_names': set(counts)}


def _stmt_ptr(function, index):
    return f'/functions/{function}/body/body/{index}'


def slice_of(src, consts):
    """一份源码 → 切片 S 的调用点、锚点与表外调用（全部带原因）。"""
    parsed = function_blocks(src)
    calls, skipped, anchors = [], [], []
    scope_by_fn = {}
    for block in parsed['blocks']:
        name = block['name']
        scope_by_fn[name] = block
        if not block['in_scope']:
            skipped.append({'function': name, 'reason': block['reason']})
            continue
        for index, stmt in enumerate(block['body']):
            kind = stmt.get('kind')
            if kind in ANCHOR_NODE:
                anchors.append({'function': name, 'index': index,
                                'source_kind': kind,
                                'ptr': _stmt_ptr(name, index),
                                'node_kind': ANCHOR_NODE[kind]})
                continue
            expr = stmt.get('expr') or {}
            if expr.get('kind') != 'invoke':
                skipped.append({'function': name, 'index': index,
                                'reason': 'call_stmt_not_invoke'})
                continue
            if (expr.get('obj') or {}).get('kind') != 'name':
                skipped.append({'function': name, 'index': index,
                                'reason': 'receiver_not_simple_name'})
                continue
            args = [classify_arg(arg, consts) for arg in expr.get('args') or []]
            calls.append({
                'function': name, 'index': index, 'line': expr.get('line'),
                'method': expr['method'], 'receiver': expr['obj']['name'],
                'ptr': _stmt_ptr(name, index) + '/expr',
                'args': args,
                'arg_texts': [arg.get('text') for arg in expr.get('args') or []],
            })
    return {'blocks': parsed['blocks'], 'calls': calls, 'skipped': skipped,
            'anchors': anchors, 'top_names': parsed['top_names'],
            'nested_names': parsed['nested_names']}


def swap_ambiguous(calls):
    """(function, method, receiver, line, 实参逐字文本) 完全相同的调用组。

    组内两条调用的所有账本可检字段都一样：若账本把它们的行互换，本片证据无法分辨。
    """
    groups = {}
    for call in calls:
        key = (call['function'], call['method'], call['receiver'],
               call['line'], tuple(call['arg_texts']))
        groups.setdefault(key, []).append(call['index'])
    return {call['ptr'] for call in calls
            if len(groups[(call['function'], call['method'],
                           call['receiver'], call['line'],
                           tuple(call['arg_texts']))]) > 1}
