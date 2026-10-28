# -*- coding: utf-8 -*-
"""closure_handlers — handler 四角色与标量/函数值二分记录。"""
from . import closure_v2
from .closure_declarations import _arg, _arg_fact, _deps_for, _ev, _ident


def _resolve_fn(row, name):
    doc = closure_v2.doc(row['path'])
    if doc and name in doc.get('functions', {}):
        fndef = doc['functions'][name]
        return {'path': row['path'], 'function': name,
                'script_sha256': row['source_sha256'], 'params':
                fndef.get('params', [])}
    return None


def handler_or_value(row, node, rules, versions):
    arg = _arg(node, 0)
    if arg is None:
        return None
    inst = next((i for i in row['translation']
                 if i['obligation'] == 'O-OPERATION'), None) or \
        next((i for i in row['translation']
              if i['obligation'] in ('O-CONDITION', 'O-COST', 'O-TARGET')),
             None)
    if inst is None:
        return None
    definition = _resolve_fn(row, arg.get('id')) if arg.get('node') == \
        'Name' else None
    if definition is not None:
        payload = {'definition': {k: definition[k]
                                  for k in ('path', 'function',
                                            'script_sha256')},
                   'params': definition['params'], 'body_domain_id': None}
        kind = 'handler_function'
        deps = []
    else:
        fact = _arg_fact(row, node, 0)
        payload = {'expr_kind': fact['value_kind'], 'const_ref':
                   fact['const_ref'], 'name': fact['name'],
                   'parent_struct': fact['parent_struct'], 'note': None}
        kind = 'value_expression'
        deps = _deps_for(fact)
    return {'id': inst['id'], 'obligation': inst['obligation'],
            'claim': 'translated', 'basis_id': None,
            'representations': [{'kind': kind, 'artifact': 'closure',
                                 'identity': _ident(row),
                                 'payload': payload}],
            'evidence': _ev(row), 'deps': deps,
            'contract_versions': versions}
