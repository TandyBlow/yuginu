# -*- coding: utf-8 -*-
"""verify_closure_expect_identity — 身份规则/接收者种类/绑定链期望值。"""
from verify_closure_context import contract, doc_at
from verify_closure_expect import (ROLE_PARAM_KINDS, creation_ptr_at, fn_of,
                                   query_binding, row_of, wiring_ptr)


def method_of(sig):
    name = sig.split('(')[0]
    for sep in (':', '.'):
        if sep in name:
            return name.rsplit(sep, 1)[-1]
    return name


def wiring_ptr_any(doc, short):
    for name in doc.get('functions', {}):
        hit = wiring_ptr(doc, name, short)
        if hit:
            return hit
    return None


def expected_identity_proof(record, node):
    path, ptr, row = row_of(record)
    doc = doc_at(path)
    fn = fn_of(ptr)
    row = row or {}
    callee = row.get('callee') or {}
    receiver = callee.get('receiver_lexical')
    method = callee.get('method')
    if callee.get('form') == 'chained_call':
        if (node.get('obj') or {}).get('method') == 'GetHandler':
            return {'rule_id': 'IR-CHAIN-RECV', 'recv_kind': 'Card',
                    'chain': lambda c: c == [ptr + '/obj', ptr]}
        return None
    std = {method_of(e['sig']) for e in contract()['prim'].get(
        'lua_std_primitives', [])}
    if receiver is None and method in std:
        return {'rule_id': 'IR-LIB-NS', 'recv_kind': 'EngineNS',
                'chain': lambda c: c[-1:] == [ptr]}
    if receiver == 'Auxiliary':
        return {'rule_id': 'IR-LIB-NS', 'recv_kind': 'Auxiliary',
                'chain': lambda c: c[-1:] == [ptr]}
    if receiver == 'bit':
        return {'rule_id': 'IR-LIB-TABLE', 'recv_kind': 'Table',
                'chain': lambda c: c[-1:] == [ptr]}
    params = (doc['functions'][fn].get('params', [])
              if fn in doc.get('functions', {}) else [])
    if receiver in params:
        idx = params.index(receiver)
        if receiver in ROLE_PARAM_KINDS:
            wiring = wiring_ptr_any(doc, fn.split('.')[-1])
            if wiring is None:
                return None
            def chain(c, w=wiring):
                return len(c) >= 3 and c[0] == f'/functions/{fn}' and \
                    c[1] == w and c[2] == ptr
            return {'rule_id': 'IR-PARAM-HANDLER',
                    'recv_kind': ROLE_PARAM_KINDS[receiver],
                    'chain': chain}
        if idx == 0 and receiver == 'c':
            def self_chain(c):
                return c[0] == f'/functions/{fn}' and c[-1] == ptr
            return {'rule_id': 'IR-PARAM-SELF', 'recv_kind': 'Card',
                    'chain': self_chain}
        return {'rule_id': 'IR-ALIAS', 'recv_kind': 'Param',
                'chain': lambda c: c[-1:] == [ptr]}
    created = creation_ptr_at(doc, ptr, receiver)
    if created:
        return {'rule_id': 'IR-LOCAL-CREATE', 'recv_kind': 'Effect',
                'chain': lambda c, p=created: c == [p, ptr]}
    bound = query_binding(doc, fn, receiver)
    if bound:
        return {'rule_id': 'IR-LOCAL-QUERY', 'recv_kind': 'Group',
                'chain': lambda c, p=bound: c == [p, ptr]}
    if receiver == 'mt':
        return {'rule_id': 'IR-FIELD-RECV', 'recv_kind': 'Table',
                'chain': lambda c: c[-1:] == [ptr]}
    return None


