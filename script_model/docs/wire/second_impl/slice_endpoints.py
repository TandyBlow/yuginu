# -*- coding: utf-8 -*-
"""slice_endpoints — 独立枚举「源码里被调用的外部终点」。

终点 = 调用表达式的被调名：方法调用取方法名（`c:GetHandler` → `GetHandler`），
普通调用取 `接收者.名字`（`Duel.SendtoGrave` → `Duel.SendtoGrave`），裸调用取名字。
本片只做**枚举与计数**，不判断它们该不该进合同——那是 Q10 的裁定范围。

同时记录接收者形态（名字/字段/下标/调用结果/字面量），因为同一个方法名挂在不同
接收者上语义不同（`c:RegisterEffect` 与 `Duel.RegisterEffect`）。
"""
from . import lua_parse_stmt, slice_effects_ast as ast_mod

SKIP_KEYS = ('text', 'line', 'span')


def _text(node):
    if not isinstance(node, dict):
        return ''
    if node.get('kind') == 'name':
        return node.get('name') or ''
    if node.get('kind') == 'field':
        return f'{_text(node.get("obj"))}.{node.get("name")}'
    if node.get('kind') == 'index':
        return f'{_text(node.get("obj"))}[...]'
    return node.get('text') or ''


def _receiver_shape(node):
    kind = (node or {}).get('kind')
    if kind == 'name':
        return 'name'
    if kind == 'field':
        return 'field'
    if kind == 'index':
        return 'index'
    if kind in ('call', 'invoke'):
        return 'call_result'
    if kind == 'string':
        return 'string'
    return str(kind)


def _endpoint(call):
    if call.get('kind') == 'invoke':
        return {'endpoint': call.get('method') or '',
                'receiver_shape': _receiver_shape(call.get('obj')),
                'receiver_text': _text(call.get('obj')),
                'form': 'method'}
    callee = call.get('callee') or {}
    if callee.get('kind') == 'field':
        return {'endpoint': f'{_text(callee.get("obj"))}.{callee.get("name")}',
                'receiver_shape': _receiver_shape(callee.get('obj')),
                'receiver_text': _text(callee.get('obj')),
                'form': 'field'}
    if callee.get('kind') == 'name':
        return {'endpoint': callee.get('name') or '',
                'receiver_shape': 'none',
                'receiver_text': '',
                'form': 'name'}
    return None


def endpoints(src):
    """→ 调用终点列表（每个调用一次，按函数分组）。"""
    out = {}
    pairs = []
    ast_mod._walk(lua_parse_stmt.parse(src), pairs, None)
    for scope, stmt in pairs:
        calls = []
        ast_mod._calls(stmt, calls)
        for call in calls:
            row = _endpoint(call)
            if row is None:
                continue
            row['line'] = call.get('line') or 0
            out.setdefault(scope, []).append(row)
    return out


def counts(by_scope):
    """→ 终点 → 出现次数（含接收者形态细分）。"""
    total = {}
    shapes = {}
    for rows in by_scope.values():
        for row in rows:
            total[row['endpoint']] = total.get(row['endpoint'], 0) + 1
            key = f"{row['endpoint']}|{row['receiver_shape']}"
            shapes[key] = shapes.get(key, 0) + 1
    return {'endpoints': dict(sorted(total.items(), key=lambda kv: -kv[1])),
            'by_shape': dict(sorted(shapes.items()))}


def summarize(by_scope):
    data = counts(by_scope)
    return {'sites': sum(data['endpoints'].values()),
            'distinct_endpoints': len(data['endpoints']),
            'distinct_shapes': len(data['by_shape'])}
