# -*- coding: utf-8 -*-
"""slice_factory — 独立解析「函数工厂 → 返回闭包 → 外层调用」的关系。

G-dynamic 的实质是什么：`aux.NecroValleyFilter()(tc)` 的**外层调用**并不是在
调用 `aux.NecroValleyFilter`，而是在调用它**返回的那个函数**。要判断语义是否
忠实，必须先只凭源码确认三件事：

1. 内层调用名解析到哪个定义（同脚本优先，其次公共库 utility.lua/procedure.lua）；
2. 该定义体里是否 `return function(...)`（即它是工厂），返回的闭包形参表是什么；
3. 外层调用的实参个数与闭包形参之间的关系（恰好/多余/不足/可变参）。

本模块只做这三件事，不判断运行时分支，也不读任何生产产物。
"""
from . import lua_parse_stmt

LIBRARIES = ('script/utility.lua', 'script/procedure.lua')


def _definitions(body):
    """顶层定义：function_def / local_function / `X = function(...)` 赋值。"""
    out = {}
    for stmt in body:
        kind = stmt.get('kind')
        if kind in ('function_def', 'local_function'):
            out[stmt['name']] = {'params': list(stmt.get('params') or []),
                                 'body': stmt.get('body') or [],
                                 'line': stmt.get('line'),
                                 'text': stmt.get('text')}
        elif kind == 'assign':
            targets = stmt.get('targets') or []
            values = stmt.get('values') or []
            if len(targets) == 1 and len(values) == 1 and \
                    values[0].get('kind') == 'function':
                out[_target_name(targets[0])] = {
                    'params': list(values[0].get('params') or []),
                    'body': values[0].get('body') or [],
                    'line': stmt.get('line'),
                    'text': stmt.get('text')}
    return out


def _target_name(node):
    if not isinstance(node, dict):
        return ''
    if node.get('kind') == 'name':
        return node.get('name') or ''
    if node.get('kind') == 'field':
        return f"{_target_name(node.get('obj'))}.{node.get('name')}"
    if node.get('kind') == 'index':
        return f'{_target_name(node.get("obj"))}[]'
    return ''


def returned_closure(body):
    """定义体里 `return function(...) ... end` → 闭包形参信息，否则 None。"""
    for stmt in body:
        if stmt.get('kind') != 'return':
            continue
        for expr in stmt.get('exprs') or []:
            if expr.get('kind') == 'function':
                return {'params': list(expr.get('params') or []),
                        'vararg': bool(expr.get('vararg')),
                        'line': expr.get('line'),
                        'text': expr.get('text'),
                        'body_calls': _calls_in(expr.get('body') or [])}
    return None


def _calls_in(body, out=None):
    """闭包体内出现的调用（名字形式，按出现顺序）。"""
    out = [] if out is None else out
    for stmt in body:
        if not isinstance(stmt, dict):
            continue
        if stmt.get('kind') in ('call', 'invoke'):
            out.append(_call_name(stmt))
        for key, value in stmt.items():
            if key == 'text':
                continue
            if isinstance(value, dict):
                _calls_in([value], out)
            elif isinstance(value, list):
                _calls_in(value, out)
    return out


def _call_name(call):
    if call.get('kind') == 'invoke':
        obj = call.get('obj') or {}
        receiver = obj.get('name') if obj.get('kind') == 'name' else ''
        return f"{receiver}:{call.get('method')}"
    callee = call.get('callee') or {}
    if callee.get('kind') == 'name':
        return callee.get('name') or ''
    if callee.get('kind') == 'field':
        obj = callee.get('obj') or {}
        receiver = obj.get('name') if obj.get('kind') == 'name' else ''
        return f"{receiver}.{callee.get('name')}"
    if callee.get('kind') == 'call':
        return '<call-of-call>'
    if callee.get('kind') == 'index':
        return '<index-call>'
    return '<expr>'


def short_name(ref):
    """`Auxiliary.X` / `aux.X` / `s.x` → 用于跨库查找的规范名。"""
    if ref.startswith('aux.') or ref.startswith('Auxiliary.'):
        return 'Auxiliary.' + ref.split('.', 1)[1]
    return ref


def arity(closures_params, vararg, arg_count):
    """外层实参个数与闭包形参的关系。"""
    if vararg:
        return 'vararg'
    if arg_count == len(closures_params):
        return 'exact'
    return 'more' if arg_count > len(closures_params) else 'fewer'


def resolve(path, ref, loader, definitions, index=None):
    """内层调用名 → 定义（同脚本优先，其次公共库）。

    给了 `index`（`source_cache.SourceIndex`）时，公共库的定义表按源码身份复用，
    不再每次重新解析；没给则保持逐次解析（小样本/单测路径）。
    """
    name = short_name(ref)
    hit = definitions.get(name) or definitions.get(ref)
    if hit is not None:
        return {'where': path, **hit}
    for library in LIBRARIES:
        candidate = (index.definitions(library) if index is not None else
                     _definitions(lua_parse_stmt.parse(loader(library))))
        candidate = candidate.get(name)
        if candidate is not None:
            return {'where': library, **candidate}
    return None


def dynamic_callee_facts(sites):
    """逐 index_call 位点 → 动态被调事实（下标表达式逐字，无法静态解析）。"""
    rows = []
    for site in sites:
        if site['shape'] != 'index_call':
            continue
        rows.append({'line': site['line'],
                     'resolution': 'dynamic_callee',
                     'callee_text': site.get('callee_text'),
                     'receiver_text': site.get('inner_callee_text'),
                     'key_text': site.get('inner_key_text'),
                     'outer_args': [a['text'] for a in site['args']],
                     'reason': '下标在运行时求值，静态不可确定被调对象'})
    return rows


def factory_facts(path, src, sites, loader):
    """逐 call_of_call 位点 → 工厂关系事实（index_call 另由
    dynamic_callee_facts 记）。"""
    definitions = _definitions(lua_parse_stmt.parse(src))
    rows = []
    for site in sites:
        if site['shape'] != 'call_of_call':
            continue
        ref = site.get('inner_callee_text') or ''
        found = resolve(path, ref, loader, definitions)
        if found is None:
            rows.append({'line': site['line'],
                         'inner_callee': ref,
                         'resolution': 'definition_not_found',
                         'outer_args': [a['text'] for a in site['args']]})
            continue
        closure = returned_closure(found['body'])
        if closure is None:
            rows.append({'line': site['line'], 'inner_callee': ref,
                         'resolution': 'not_a_factory',
                         'definition': {'where': found['where'],
                                        'line': found['line'],
                                        'params': found['params']},
                         'outer_args': [a['text'] for a in site['args']]})
            continue
        rows.append({
            'line': site['line'],
            'inner_callee': ref,
            'resolution': 'returns_closure',
            'definition': {'where': found['where'], 'line': found['line'],
                           'params': found['params']},
            'closure': {'params': closure['params'],
                        'vararg': closure['vararg'],
                        'line': closure['line'],
                        'calls': closure['body_calls']},
            'inner_args': site.get('inner_arg_texts') or [],
            'outer_args': [a['text'] for a in site['args']],
            'arity': arity(closure['params'], closure['vararg'],
                           len(site['args']))})
    return rows
