# -*- coding: utf-8 -*-
"""correspondence_map_call — 调用节点的形状分类与位点记录（纯函数）。"""


def _text(node):
    return node.get('text', '') if isinstance(node, dict) else ''


def shape(node):
    """`Call` 的 callee 形态 → 切片形状名。"""
    kind = (node.get('callee') or {}).get('kind')
    return {'field': 'field_call', 'name': 'name_call', 'call': 'call_of_call',
            'index': 'index_call', 'paren': 'paren_call'}.get(kind,
                                                             'other_call')


def record(node, ptr, function, stmt_line, v2_kind, shape_name,
           consts=frozenset()):
    """调用节点 → 位点记录（位置、形状、逐字文本、接收者/方法、实参分类）。"""
    from .correspondence_source import classify_arg
    callee = node.get('callee') or {}
    row = {'ptr': ptr, 'function': function, 'line': node.get('line'),
           'stmt_line': stmt_line, 'v2_kind': v2_kind, 'shape': shape_name,
           'call_text': _text(node),
           'args_texts': [_text(arg) for arg in node.get('args') or []],
           'args': [classify_arg(arg, consts) for arg in node.get('args') or []]}
    if shape_name == 'invoke':
        row.update(method=node.get('method'), receiver=_text(node.get('obj')),
                   receiver_kind=(node.get('obj') or {}).get('kind'),
                   inner_callee_text=None)
    elif shape_name in ('field_call', 'name_call'):
        row.update(method=callee.get('name'), receiver=_text(callee.get('obj')),
                   receiver_kind=(callee.get('obj') or {}).get('kind'),
                   inner_callee_text=_text(callee))
    elif shape_name == 'call_of_call':
        row.update(method=None, receiver=None,
                   inner_callee_text=_text(callee.get('callee')),
                   inner_arg_texts=[_text(arg) for arg in
                                    callee.get('args') or []])
    elif shape_name == 'index_call':
        row.update(method=None, receiver=_text(callee.get('obj')),
                   receiver_kind=(callee.get('obj') or {}).get('kind'),
                   inner_callee_text=_text(callee))
    else:
        row.update(method=None, receiver=None, receiver_kind=None,
                   inner_callee_text=_text(callee))
    return row
