# -*- coding: utf-8 -*-
"""closure_handlers — handler 四角色与标量/函数值二分记录。"""
from . import closure_v2
from .closure_declarations import _arg, _arg_fact, _deps_for, _ev, _ident
from .closure_identity import handler_ref

OMEGA = set()  # bound by run: Ω 键集（handler 体内义务键）


def bind(omega):
    global OMEGA
    OMEGA = set(omega)


def _body_keys(path, fn):
    prefix = f'{path}#/functions/{fn}/'
    return sorted(k for k in OMEGA if k.startswith(prefix))


def _resolve_fn(row, arg):
    name = handler_ref(arg)
    if not name:
        return None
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
    definition = _resolve_fn(row, arg)
    if definition is not None:
        payload = {'definition': {k: definition[k]
                                  for k in ('path', 'function',
                                            'script_sha256')},
                   'params': definition['params'], 'body_domain_id': None}
        kind = 'handler_function'
        deps = [{'kind': 'instance', 'key': key, 'domain_ref': None,
                 'primitive_id': None}
                for key in _body_keys(row['path'], definition['function'])]
    else:
        fact = _arg_fact(row, node, 0)
        payload = {'expr_kind': fact['value_kind'], 'const_ref':
                   fact['const_ref'], 'name': fact['name'],
                   'parent_struct': fact['parent_struct'], 'note': None}
        kind = 'value_expression'
        deps = _deps_for(fact)
    evidence = _ev(row)
    if kind == 'handler_function':
        evidence['target_refs'] = [
            {'path': definition['path'], 'artifact': 'closure',
             'key': f"{definition['path']}#/functions/"
                    f"{definition['function']}",
             'ptr': f"/functions/{definition['function']}",
             'sha256': definition['script_sha256']}]
    return {'id': inst['id'], 'obligation': inst['obligation'],
            'claim': 'translated', 'basis_id': None,
            'representations': [{'kind': kind, 'artifact': 'closure',
                                 'identity': _ident(row),
                                 'payload': payload}],
            'evidence': evidence, 'deps': deps,
            'contract_versions': versions}
