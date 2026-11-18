# -*- coding: utf-8 -*-
"""closure_structure — O-REPR-STRUCT 的 struct_slot 载荷（照录不求值）。"""
from . import closure_v2

SLOT_KEYS = ('body', 'values', 'args', 'branches', 'orelse', 'cond', 'lhs',
             'rhs', 'expr', 'targets', 'obj', 'callee', 'method', 'op',
             'name', 'id', 'value',
             'iter_exprs', 'var', 'start', 'stop', 'params', 'label')


def payload(path, ptr):
    node = closure_v2.try_node(path, ptr)
    if not isinstance(node, dict):
        return None
    kind = node.get('node')
    data = {'node_kind': kind, 'child_keys': [k for k in node
                                              if k in SLOT_KEYS],
            'op': node.get('op'), 'literal': None, 'const_ref': None,
            'name': node.get('id') or node.get('method')
            or node.get('name')}
    if kind == 'Lit':
        data['literal'] = node.get('value')
    elif kind == 'ConstRef':
        data['const_ref'] = node.get('name')
    elif kind == 'Field':
        data['name'] = node.get('name')
    return data


def build(row, versions):
    data = payload(row['path'], row['ptr'])
    if data is None:
        return None
    return {'id': _inst(row, 'O-REPR-STRUCT'), 'obligation': 'O-REPR-STRUCT',
            'claim': 'translated', 'basis_id': None,
            'representations': [{'kind': 'struct_slot', 'artifact': 'closure',
                                 'identity': _ident(row), 'payload': data}],
            'evidence': _evidence(row), 'deps': [],
            'contract_versions': versions}


def _inst(row, obligation):
    for inst in row['translation']:
        if inst['obligation'] == obligation and inst['id'].startswith(
                row['path'] + '#' + row['ptr'] + '#' + obligation):
            return inst['id']
    return f"{row['path']}#{row['ptr']}#{obligation}"


def _ident(row):
    fn = row.get('function')
    return {'path': row['path'], 'function': fn,
            'script_sha256': row['source_sha256']}


def _evidence(row):
    return {'source_ptr': row['ptr'], 'source_sha256': row['source_sha256'],
            'target_refs': []}
