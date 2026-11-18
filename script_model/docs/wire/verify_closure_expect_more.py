# -*- coding: utf-8 -*-
"""verify_closure_expect_more — 身份/原语/生命周期/声明/值表达式独立推导。"""
from verify_closure_common import arg, body_of, try_resolve, value_fact
from verify_closure_context import contract, doc_at, ledger_rows
from verify_closure_expect import (creation_ptr_at, fn_of,
                                   library_creation_at, param_binding, row_of,
                                   walk_stmts)


from verify_closure_expect_identity import method_of


def expected_primitive(node):
    """源调用 → 合同条目；返回 (entry|None, ref_kind)。"""
    kind = (node or {}).get('node')
    if kind == 'Call':
        callee = node.get('callee') or {}
        method = callee.get('name') or callee.get('id')
    elif kind == 'Invoke':
        method = node.get('method')
    else:
        return None, None
    entry = None
    for sec in ('engine_endpoints', 'lib_domain_functions',
                'lib_refs_non_domain', 'lua_std_primitives'):
        for item in contract()['prim'].get(sec, []):
            if method_of(item['sig']) == method:
                entry = item
    if entry is None:
        return None, None
    return entry, 'function_domain' if entry.get('domain') else 'primitive'


def expected_decl_payload(record, node):
    path, ptr, row = row_of(record)
    row = row or {}
    roles = row.get('roles') or []
    if not roles:
        return None
    var = (row.get('callee') or {}).get('receiver_lexical')
    binding = creation_ptr_at(doc_at(path), ptr, var) if var else None
    arg0 = arg(node, 0)
    fact = value_fact(arg0)
    if fact['kind'] == 'lit':
        arg_payload = {'value_kind': 'lit', 'literal': fact['value'],
                       'const_ref': None, 'name': None,
                       'parent_struct': None}
    else:
        arg_payload = {'value_kind': fact['kind'], 'literal': None,
                       'const_ref': arg0.get('name')
                       if fact['kind'] == 'const_ref' else None,
                       'name': arg0.get('id') if fact['kind'] == 'name'
                       else None,
                       'parent_struct': {
                           'key': f'{path}#{ptr}#O-REPR-STRUCT',
                           'slot_ptr': f'{ptr}/args/0'}}
    return {'role': roles[0], 'effect_binding': binding, 'arg': arg_payload}


def expected_value_expression(record, node):
    path, ptr, _row = row_of(record)
    arg0 = arg(node, 0)
    fact = value_fact(arg0)
    if fact['kind'] == 'lit' or fact['kind'] not in ('const_ref', 'name',
                                                     'expr'):
        return None
    note = None
    fn = fn_of(ptr)
    if arg0.get('node') == 'Name' and \
            arg0.get('id') in doc_at(path)['functions'][fn]['params']:
        params = doc_at(path)['functions'][fn]['params']
        _refs, _keys, note = param_binding(path, fn, arg0['id'],
                                           params.index(arg0['id']))
    return {'expr_kind': fact['kind'],
            'const_ref': arg0.get('name') if fact['kind'] == 'const_ref'
            else None,
            'name': arg0.get('id') if fact['kind'] == 'name' else None,
            'parent_struct': {'key': f'{path}#{ptr}#O-REPR-STRUCT',
                              'slot_ptr': f'{ptr}/args/0'},
            'note': note}


def _effect_context(record):
    path, ptr, _row = row_of(record)
    doc = doc_at(path)
    if ptr.startswith('/effects/'):
        idx = int(ptr.split('/')[2])
        effect = doc['effects'][idx]
        owner = (effect.get('node_id') or '').split('@')[0]
        for name in doc.get('functions', {}):
            for stmt, p in walk_stmts(body_of(doc, name),
                                      f'/functions/{name}/body/body'):
                if stmt.get('node') == 'LocalAssign' and \
                        (stmt.get('values') or [{}])[0] == effect.get(
                            'creation'):
                    creation = p + '/values/0'
                    lib = library_creation_at(doc, creation, owner)
                    return (name, owner, creation,
                            [{'ledger_ptr': ptr}],
                            'library_return' if lib else 'local_create',
                            lib[1] if lib else None)
        return None
    fn = fn_of(ptr)
    node = try_resolve(doc, ptr)
    if not isinstance(node, dict):
        return None
    if (node.get('callee') or {}).get('name') == 'CreateEffect':
        for stmt, p in walk_stmts(body_of(doc, fn),
                                  f'/functions/{fn}/body/body'):
            if p + '/values/0' == ptr and stmt.get('node') == 'LocalAssign':
                return (fn, stmt['targets'][0].get('id'), ptr, [],
                        'local_create', None)
        return None
    owner = (arg(node, 0) or {}).get('id')
    creation = creation_ptr_at(doc, ptr, owner) if owner else None
    origin, lib_ptr = 'local_create', None
    if creation is None and owner:
        lib = library_creation_at(doc, ptr, owner)
        if lib:
            creation, lib_ptr = lib
            origin = 'library_return'
    if creation is None:
        return None
    return fn, owner, creation, [], origin, lib_ptr


def expected_lifecycle(record):
    got = _effect_context(record)
    if got is None:
        return None
    fn, owner, creation, ledger_refs, origin, lib_ptr = got
    path = record['id'].split('#')[0]
    omega = contract()['omega']
    assembly = []
    for (p, ptr2), other in ledger_rows().items():
        if p != path or other.get('function') != fn:
            continue
        if (other.get('callee') or {}).get('receiver_lexical') != owner:
            continue
        key = f'{path}#{ptr2}#O-DECL-ATTR'
        if key in omega:
            assembly.append(key)
    reg = None
    for (p, ptr2), other in ledger_rows().items():
        if p != path or other.get('function') != fn:
            continue
        if (other.get('callee') or {}).get('method') != 'RegisterEffect':
            continue
        node = try_resolve(doc_at(path), ptr2)
        if isinstance(node, dict) and (arg(node, 0) or {}).get('id') == owner:
            reg = {'call_ptr': ptr2, 'receiver_kind': 'Card',
                   'arg_ptr': ptr2 + '/args/0'}
    if reg is None:
        return None
    return {'creation': {'call_ptr': creation, 'owner_kind': 'Card',
                         'origin': origin, 'lib_creation_ptr': lib_ptr,
                         'source_candidates': [{'ptr': creation,
                                                'verdict': 'used',
                                                'reason': '库函数返回创建点（utility.lua）'
                                                          if origin == 'library_return'
                                                          else '唯一创建点'}]},
            'assembly': sorted(assembly),
            'registration': reg,
            'runtime_context': {'owner': owner, 'range': None},
            'source_ledger_refs': ledger_refs}
