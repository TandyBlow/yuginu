# -*- coding: utf-8 -*-
"""closure_domain — Q-CONTRACT-DOMAIN 的 `domain_call_slot` 兜底记录。

只处理开放实例中**指针本身是调用表达式**、但义务构造器没有产记录的形态：
把终点名、接收者位置和实参事实写成 `domain_call_slot`，id 仍用该实例 id。
非调用指针不兜底（结构原子已表达）。
"""
from . import closure_deps, closure_v2


def _kind(node):
    kind = node.get('node')
    return 'Index' if kind == 'DynIndex' else kind


def _receiver(node, ptr):
    if node.get('node') == 'Invoke':
        obj = node.get('obj') or {}
        return {'kind': _kind(obj), 'ptr': f"{ptr}/obj"}
    callee = node.get('callee') or {}
    if callee.get('node') == 'Field':
        obj = callee.get('obj') or {}
        return {'kind': _kind(obj), 'ptr': f"{ptr}/callee/obj"}
    return {'kind': _kind(callee), 'ptr': f"{ptr}/callee"}


def _endpoint(node):
    if node.get('node') == 'Invoke':
        return node.get('method')
    callee = node.get('callee') or {}
    obj = callee.get('obj') or {}
    if callee.get('node') == 'Field' and obj.get('node') == 'Name':
        return f"{obj.get('id')}.{callee.get('name')}"
    if callee.get('node') == 'Call':
        return '<dynamic>'
    if callee.get('node') == 'DynIndex':
        return '<indexed>'
    return callee.get('name') or callee.get('id')


def build(row, inst, versions):
    node = closure_v2.try_node(row['path'], row['ptr'])
    if not isinstance(node, dict) or node.get('node') not in ('Invoke',
                                                              'Call'):
        return None
    endpoint = _endpoint(node)
    if not endpoint:
        return None
    with_ptr = dict(node)
    with_ptr['_ptr'] = row['ptr']
    payload = {'endpoint': endpoint, 'call_ptr': row['ptr'],
               'receiver': _receiver(node, row['ptr']),
               'args': closure_deps.arg_facts(with_ptr), 'order': 0}
    rep = {'kind': 'domain_call_slot', 'artifact': 'closure',
           'identity': {'path': row['path'],
                        'function': row.get('function'),
                        'script_sha256': row['source_sha256']},
           'payload': payload}
    return {'id': inst['id'], 'obligation': inst['obligation'],
            'claim': 'translated', 'basis_id': None,
            'representations': [rep],
            'evidence': {'source_ptr': row['ptr'],
                         'source_sha256': row['source_sha256'],
                         'target_refs': []},
            'deps': [], 'contract_versions': versions}
