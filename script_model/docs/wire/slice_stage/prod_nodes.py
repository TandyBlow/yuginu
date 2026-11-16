# -*- coding: utf-8 -*-
"""prod_nodes — 生产 V2 调用节点的读取与形状判定（比较阶段用）。

只做结构读取：把 V2 文档里所有 Call/Invoke 节点连同指针取出，并给出形状、
方法名、接收者名。签名归一在 second_impl.slice_norm（独立侧模块，不依赖生产）。
"""

KINDS = ('Call', 'Invoke')


def _walk_prod(node, ptr, out):
    if isinstance(node, dict):
        if node.get('node') in KINDS:
            out.append({'ptr': ptr, 'node': node})
        for key, value in node.items():
            if isinstance(value, (dict, list)):
                _walk_prod(value, f'{ptr}/{key}', out)
    elif isinstance(node, list):
        for i, value in enumerate(node):
            _walk_prod(value, f'{ptr}/{i}', out)


def production_calls(doc):
    out = []
    _walk_prod(doc, '', out)
    return out


def _prod_shape(node):
    kind = node.get('node')
    if kind == 'Call':
        callee = node.get('callee') or {}
        if callee.get('node') == 'Call':
            return 'call_of_call'
        if callee.get('node') in ('Index', 'DynIndex'):
            return 'index_call'
        if callee.get('node') == 'Field':
            return 'field_call'
        return 'name_call'
    return 'method_call'


def _prod_method(node):
    if node.get('node') == 'Invoke':
        return node.get('method')
    callee = node.get('callee') or {}
    return callee.get('name') if callee.get('node') == 'Field' else None


def _prod_receiver(node):
    if node.get('node') == 'Invoke':
        obj = node.get('obj') or {}
    else:
        obj = (node.get('callee') or {}).get('obj') or {}
    return obj.get('id') if obj.get('node') == 'Name' else None


