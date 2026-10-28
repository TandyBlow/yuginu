# -*- coding: utf-8 -*-
"""verify_closure_expect_deps — handler/依赖/目标引用期望值。"""
from verify_closure_common import arg, handlername, try_resolve
from verify_closure_context import DOMAIN_PATH, contract, doc_at
from verify_closure_expect import (contract_sha, fn_of, param_binding,
                                   resolve_def, row_of)


def body_keys(path, fn):
    prefix = f'{path}#/functions/{fn}/'
    return sorted(k for k in contract()['omega'] if k.startswith(prefix))


def expected_handler(record, node):
    path, ptr, _row = row_of(record)
    doc = doc_at(path)
    fn = fn_of(ptr)
    arg0 = arg(node, 0)
    ref = handlername(arg0)
    definition = resolve_def(path, ref)
    bind_keys = set()
    if definition is None and (arg0 or {}).get('node') == 'Name' and fn:
        params = doc['functions'][fn].get('params', [])
        if arg0.get('id') not in params:
            return None
        index = params.index(arg0['id'])
        refs, bind_keys, _note_text = param_binding(path, fn, arg0['id'],
                                                    index)
        if len(refs) != 1:
            return None
        definition = resolve_def(path, next(iter(refs)))
    if definition is None:
        return None
    return {'definition': {k: definition[k] for k in
                           ('path', 'function', 'script_sha256')},
            'params': definition['params'],
            'body_domain_id': definition['function']
            if definition['function'] in contract()['domains'] else None,
            '_bind_keys': bind_keys}


def expected_deps(record, payload):
    """按源语义推出的必要依赖集合（canonical 排序、逐字段）。"""
    ob = record['obligation']
    path, ptr, _row = row_of(record)
    if ob == 'O-DEP':
        target = payload.get('target') or {}
        if target.get('ref_kind') == 'function_domain':
            return [{'kind': 'function_domain', 'key': None,
                     'domain_ref': {'domain_id': target.get('domain_id')},
                     'primitive_id': None}]
        return []
    if ob == 'O-DECL-ATTR':
        parent = (payload.get('arg') or {}).get('parent_struct')
        return [{'kind': 'instance', 'key': parent['key'],
                 'domain_ref': None, 'primitive_id': None}] if parent else []
    if ob in ('O-CONDITION', 'O-COST', 'O-TARGET', 'O-OPERATION'):
        if payload.get('definition'):
            definition = payload['definition']
            keys = set(body_keys(definition['path'],
                                 definition['function']))
            expected = expected_handler(record,
                                        try_resolve(doc_at(path), ptr))
            if expected:
                keys |= expected['_bind_keys']
            return [{'kind': 'instance', 'key': k, 'domain_ref': None,
                     'primitive_id': None} for k in sorted(keys)]
        parent = payload.get('parent_struct')
        return [{'kind': 'instance', 'key': parent['key'],
                 'domain_ref': None, 'primitive_id': None}] if parent else []
    if ob == 'O-REG':
        return [{'kind': 'instance', 'key': k, 'domain_ref': None,
                 'primitive_id': None}
                for k in payload.get('assembly') or []]
    return []


def expected_refs(record, payload):
    if record['obligation'] in ('O-CONDITION', 'O-COST', 'O-TARGET',
                                'O-OPERATION') and payload.get('definition'):
        d = payload['definition']
        return [{'path': d['path'], 'artifact': 'closure',
                 'key': f"{d['path']}#/functions/{d['function']}",
                 'ptr': f"/functions/{d['function']}",
                 'sha256': d['script_sha256']}]
    if record['obligation'] == 'O-DEP' and \
            (payload.get('target') or {}).get('ref_kind') == 'function_domain':
        fn = payload['target']['domain_id']
        return [{'path': DOMAIN_PATH, 'artifact': 'closure',
                 'key': f'{DOMAIN_PATH}#/functions/{fn}',
                 'ptr': f'/functions/{fn}', 'sha256': contract_sha(
                     DOMAIN_PATH)}]
    return []
