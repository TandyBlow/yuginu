# -*- coding: utf-8 -*-
"""closure_declarations — 声明槽/码册/限制/时长/handler/值表达式记录。"""
from . import closure_v2

CODE_CLASSES = None  # bound by run


def _struct_key(row):
    return f"{row['path']}#{row['ptr']}#O-REPR-STRUCT"


def _ident(row):
    return {'path': row['path'], 'function': row.get('function'),
            'script_sha256': row['source_sha256']}


def _ev(row):
    return {'source_ptr': row['ptr'], 'source_sha256': row['source_sha256'],
            'target_refs': []}


def _arg(node, i=0):
    args = node.get('args', []) or []
    return args[i] if len(args) > i else None


def _arg_fact(row, node, i):
    arg = _arg(node, i)
    if arg is None:
        return {'value_kind': 'lit', 'literal': None, 'const_ref': None,
                'name': None, 'parent_struct': None}
    kind = arg.get('node')
    if kind == 'Lit':
        return {'value_kind': 'lit', 'literal': arg.get('value'),
                'const_ref': None, 'name': None, 'parent_struct': None}
    ref = arg.get('name') if kind == 'ConstRef' else arg.get('id')
    return {'value_kind': 'const_ref' if kind == 'ConstRef' else
            ('name' if kind == 'Name' else 'expr'),
            'literal': None, 'const_ref': arg.get('name')
            if kind == 'ConstRef' else None, 'name': arg.get('id')
            if kind == 'Name' else None,
            'parent_struct': {'key': _struct_key(row),
                              'slot_ptr': f"{row['ptr']}/args/{i}"}}


def _deps_for(fact):
    return ([{'kind': 'instance', 'key': fact['parent_struct']['key'],
              'domain_ref': None, 'primitive_id': None}]
            if fact.get('parent_struct') else [])


def decl_slot(row, node, rules, versions):
    role = rules.set_role(row['callee']['method'])
    if role is None:
        return None
    fact = _arg_fact(row, node, 0)
    var = (row['callee'] or {}).get('receiver_lexical')
    binding = closure_v2.creation_ptr(row['path'], row['function'], var) \
        if var else None
    payload = {'role': role, 'effect_binding': binding, 'arg': fact}
    for inst in row['translation']:
        if inst['obligation'] == 'O-DECL-ATTR':
            return {'id': inst['id'], 'obligation': 'O-DECL-ATTR',
                    'claim': 'translated', 'basis_id': None,
                    'representations': [{'kind': 'decl_slot',
                                         'artifact': 'closure',
                                         'identity': _ident(row),
                                         'payload': payload}],
                    'evidence': _ev(row), 'deps': _deps_for(fact),
                    'contract_versions': versions}
    return None


def _const_chain(node, out):
    if node.get('node') == 'ConstRef':
        out.append(node.get('name'))
    elif node.get('node') == 'BinOp' and node.get('op') == '+':
        _const_chain(node.get('lhs'), out)
        _const_chain(node.get('rhs'), out)


def code_slot(row, node, rows, rules, versions):
    var = (row['callee'] or {}).get('receiver_lexical')
    code_arg = _arg(node, 0)
    code = code_arg.get('name') if code_arg and code_arg.get('node') == \
        'ConstRef' else None
    if code is None:
        return None
    effect_type = None
    ctx_flags = {'range': None, 'target_range': None, 'property_flags': []}
    for (path, ptr), other in rows.items():
        if path != row['path'] or other.get('function') != row['function']:
            continue
        method = (other.get('callee') or {}).get('method')
        recv = (other.get('callee') or {}).get('receiver_lexical')
        if recv != var or method not in ('SetType', 'SetRange',
                                         'SetTargetRange', 'SetProperty'):
            continue
        other_node = closure_v2.try_node(path, ptr)
        consts = []
        _const_chain(_arg(other_node, 0), consts)
        if method == 'SetType':
            effect_type = '+'.join(consts)
        elif method == 'SetRange':
            ctx_flags['range'] = consts[0] if consts else None
        elif method == 'SetTargetRange':
            ctx_flags['target_range'] = f'{consts[0]}|{consts[1]}' \
                if len(consts) >= 2 else None
        else:
            ctx_flags['property_flags'] = consts
    if effect_type is None or rules.code_class(effect_type, code) is None:
        return None
    payload = {'effect_type': effect_type, 'code': code,
               'code_class': rules.code_class(effect_type, code),
               'assembly_ctx': ctx_flags}
    for inst in row['translation']:
        if inst['obligation'] == 'O-TRIGGER':
            return {'id': inst['id'], 'obligation': 'O-TRIGGER',
                    'claim': 'translated', 'basis_id': None,
                    'representations': [{'kind': 'code_slot',
                                         'artifact': 'closure',
                                         'identity': _ident(row),
                                         'payload': payload}],
                    'evidence': _ev(row), 'deps': [],
                    'contract_versions': versions}
    return None


def limit_slot(row, node, rules, versions):
    count_arg = _arg(node, 0)
    if not count_arg or count_arg.get('node') != 'Lit':
        return None
    code_arg = _arg(node, 1)
    flags, code_expr = [], None
    if code_arg is not None:
        consts = []
        _const_chain(code_arg, consts)
        flags = [c for c in consts if c.startswith('EFFECT_COUNT_CODE')]
        code_expr = {'value_kind': 'const_ref' if code_arg.get('node') ==
                     'ConstRef' else 'expr', 'const_ref': consts[0]
                     if code_arg.get('node') == 'ConstRef' else None,
                     'ptr': f"{row['ptr']}/args/1"}
    payload = {'count': count_arg.get('value'), 'code_expr': code_expr,
               'scope_flags': flags}
    for inst in row['translation']:
        if inst['obligation'] == 'O-LIMIT':
            return {'id': inst['id'], 'obligation': 'O-LIMIT',
                    'claim': 'translated', 'basis_id': None,
                    'representations': [{'kind': 'limit_slot',
                                         'artifact': 'closure',
                                         'identity': _ident(row),
                                         'payload': payload}],
                    'evidence': _ev(row), 'deps': [],
                    'contract_versions': versions}
    return None


def duration_slot(row, node, rules, versions):
    mask_arg = _arg(node, 0)
    members = []
    _const_chain(mask_arg, members)
    if not members:
        return None
    count_arg = _arg(node, 1)
    payload = {'mask_members': members,
               'count': count_arg.get('value') if count_arg else None}
    for inst in row['translation']:
        if inst['obligation'] == 'O-DURATION':
            return {'id': inst['id'], 'obligation': 'O-DURATION',
                    'claim': 'translated', 'basis_id': None,
                    'representations': [{'kind': 'duration_slot',
                                         'artifact': 'closure',
                                         'identity': _ident(row),
                                         'payload': payload}],
                    'evidence': _ev(row), 'deps': [],
                    'contract_versions': versions}
    return None
