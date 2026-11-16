# -*- coding: utf-8 -*-
"""slice_literals — 独立提取「每个函数里的字面量值」，并单列拼写信息。

两件事分开做，因为它们是两种不同的事实：
1. **值**：字面量求值后的数字/字符串内容。两侧必须一致——不一致就是语义差异；
2. **拼写**：源码里写的原样（`0x1F` / `31` / `1e3` / `1.0`）。生产的表示只存值，
   拼写不保留，这是**表示覆盖**问题，不是对错问题。

只读源码，不读生产记录；归一规则复用 `slice_norm.number_value`（十六进制按整数读）。
"""
import re

from . import lua_parse_stmt, slice_norm

SKIP_KEYS = ('text', 'line', 'span')


def _spelling_kind(text):
    raw = str(text).strip()
    if raw.lower().startswith('0x'):
        return 'hex'
    if 'e' in raw.lower():
        return 'exponent'
    if '.' in raw:
        return 'float'
    return 'decimal'


def walk_literals(node, out):
    """收集数字字面量 (值签名, 拼写种类, 原文)。"""
    if isinstance(node, list):
        for item in node:
            walk_literals(item, out)
        return
    if not isinstance(node, dict):
        return
    if node.get('kind') == 'number':
        text = node.get('value') or node.get('text') or ''
        value = slice_norm.number_value(text)
        out.append((value, _spelling_kind(text), str(text).strip()))
    elif node.get('kind') == 'literal':
        value = node.get('value')
        if value == 'nil':
            out.append((('nil',), 'nil', 'nil'))
        elif value in ('true', 'false'):
            out.append((('bool', value == 'true'), 'bool', value))
        else:
            out.append((('unknown', str(value)), 'other', str(value)))
    elif node.get('kind') == 'string':
        out.append((('string', slice_norm._string_body(node.get('text'))),
                    'string', str(node.get('text') or '')))
    for key, value in node.items():
        if key in SKIP_KEYS:
            continue
        walk_literals(value, out)


def function_literals(src):
    """顶层函数 → 字面量列表（值签名、拼写种类、原文）。"""
    out = {}
    for stmt in lua_parse_stmt.parse(src):
        name = None
        body = None
        if stmt.get('kind') in ('function_def', 'local_function'):
            name = stmt.get('name') or ''
            body = stmt.get('body') or []
        elif stmt.get('kind') == 'assign':
            values = stmt.get('values') or []
            if len(values) == 1 and values[0].get('kind') in ('function',
                                                              'function_def'):
                target = (stmt.get('targets') or [{}])[0]
                name = _target_text(target)
                body = values[0].get('body') or []
        if not name or body is None:
            continue
        found = []
        walk_literals(body, found)
        out[name] = found
    return out


def _target_text(node):
    if not isinstance(node, dict):
        return str(node)
    if node.get('kind') == 'name':
        return node.get('name') or ''
    if node.get('kind') == 'field':
        return f'{_target_text(node.get("obj"))}.{node.get("name")}'
    return node.get('text') or ''


def value_key(value):
    """值签名 → 可比较文本（整数/浮点分开，避免 1 与 1.0 混同）。"""
    if not isinstance(value, tuple):
        return repr(value)
    tag = value[0]
    if tag == 'nil':
        return 'nil'
    if tag in ('bool', 'string', 'unknown'):
        return f'{tag}:{value[1]}'
    if tag is None:
        return f'raw:{value[1]}'
    if tag in ('int', 'float'):
        return f'{tag}:{value[1]}'
    # 独立侧的数值签名是 (是否整数, 值)
    return f'{"int" if tag else "float"}:{value[1]}'


def summarize(literals_by_function):
    kinds = {}
    total = 0
    for rows in literals_by_function.values():
        for _value, kind, _text in rows:
            kinds[kind] = kinds.get(kind, 0) + 1
            total += 1
    return {'literals': total, 'by_spelling': dict(sorted(kinds.items()))}


def spelling_loss(literals_by_function):
    """拼写与值的规范写法不同的字面量（生产只存值，这些拼写信息会丢）。"""
    lost = 0
    samples = []
    for name, rows in literals_by_function.items():
        for value, kind, text in rows:
            if kind in ('string', 'nil', 'bool', 'other'):
                continue
            canonical = text
            if not isinstance(value, tuple) or value[0] is None:
                continue
            if value[0] is True:
                canonical = str(value[1])
            else:
                canonical = repr(value[1])
            if text != canonical:
                lost += 1
                if len(samples) < 5:
                    samples.append({'function': name, 'text': text,
                                    'canonical': canonical, 'kind': kind})
    return {'spelling_differs_from_value': lost, 'samples': samples}
