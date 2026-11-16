# -*- coding: utf-8 -*-
"""closure_lifecycle — O-REG 生命周期记录（V2 调用行取证，反自引）。"""
from . import closure_scope, closure_v2
from .closure_rules import SET_ROLE

DECL_METHODS = {m for m, r in SET_ROLE.items()
                if r.startswith(('effect_', 'handler_'))}
CREATE_METHODS = ('CreateEffect', 'Clone')


def _ident(row):
    return {'path': row['path'], 'function': row.get('function'),
            'script_sha256': row['source_sha256']}


def _ev(row):
    return {'source_ptr': row['ptr'], 'source_sha256': row['source_sha256'],
            'target_refs': []}


def _effect_var(row, node):
    """Effect-object variable this row manipulates (create target or arg)."""
    if (row['callee'] or {}).get('method') in CREATE_METHODS:
        stmt = closure_v2.try_node(row['path'],
                                   row['ptr'].rsplit('/values/', 1)[0])
        targets = stmt.get('targets', []) if isinstance(stmt, dict) else []
        return targets[0].get('id') if targets else None
    arg = (node.get('args') or [None])[0]
    return arg.get('id') if isinstance(arg, dict) else None


def _record(row, rows, var, ledger_ptr):
    fn = row['function']
    creation = (closure_v2.creation_ptr(row['path'], fn, var) or
                closure_scope.creation_ptr_unique(row['path'], fn, var))         if var else None
    assembly, registration = [], {'call_ptr': None, 'receiver_kind': None,
                                  'arg_ptr': None}
    for (path, ptr), other in rows.items():
        if path != row['path'] or other.get('function') != fn:
            continue
        method = (other.get('callee') or {}).get('method')
        recv = (other.get('callee') or {}).get('receiver_lexical')
        if method in DECL_METHODS and recv == var:
            assembly.append(f'{path}#{ptr}#O-DECL-ATTR')
        if method == 'RegisterEffect':
            other_node = closure_v2.try_node(path, ptr)
            arg = (other_node.get('args') or [{}])[0] if other_node else {}
            if arg.get('id') == var:
                registration = {'call_ptr': ptr, 'receiver_kind': 'Card',
                                'arg_ptr': f'{ptr}/args/0'}
    if creation is None or not assembly or not registration['call_ptr']:
        return None
        return None
    return {
        'creation': {'call_ptr': creation, 'owner_kind': 'Card',
                     'source_candidates': [{'ptr': creation,
                                            'verdict': 'used',
                                            'reason': '唯一创建点'}]},
        'assembly': sorted(assembly),
        'registration': registration,
        'runtime_context': {'owner': var, 'range': None},
        'source_ledger_refs': ([{'ledger_ptr': ledger_ptr}]
                               if ledger_ptr else [])}


def _fn_of_creation(path, creation, rows, span=None):
    """创建点所属函数：有 span 时按 span 精确匹配（同形创建点不串行）。

    多张卡把 `local e1..e7=Effect.CreateEffect(c)` 写成完全相同的表达式，
    只比节点会把无 scope 的 /effects/N 行认到错的函数；span（源行/节点号）
    把歧义消掉。
    """
    fallback = None
    for (path2, ptr), other in rows.items():
        if path2 != path or (other.get('callee') or {}).get('method') \
                not in CREATE_METHODS:
            continue
        if closure_v2.try_node(path, ptr) != creation:
            continue
        if span is not None:
            if other.get('span') == span:
                return other.get('function')
            continue
        if fallback is None:
            fallback = other.get('function')
    return fallback


def build(row, rows, versions):
    node = closure_v2.try_node(row['path'], row['ptr'])
    if not isinstance(node, dict):
        return None
    ledger_ptr = row['ptr'] if row['ptr'].startswith('/effects/') else None
    if ledger_ptr:
        raw = node.get('node_id') or ''
        var, _, scope = raw.partition('@')
        if scope:
            fn = next((name for name in closure_v2.doc(row['path'])
                       ['functions'] if name.endswith('.' + scope)
                       or name == scope), None)
        else:
            fn = _fn_of_creation(row['path'], node.get('creation'), rows,
                                 node.get('span'))
        row = dict(row)
        row['function'] = fn
    else:
        var = _effect_var(row, node)
    payload = _record(row, rows, var, ledger_ptr)
    if payload is None:
        return None
    for inst in row['translation']:
        if inst['obligation'] == 'O-REG':
            deps = [{'kind': 'instance', 'key': key, 'domain_ref': None,
                     'primitive_id': None} for key in payload['assembly']]
            return {'id': inst['id'], 'obligation': 'O-REG',
                    'claim': 'translated', 'basis_id': None,
                    'representations': [{'kind': 'lifecycle_record',
                                         'artifact': 'closure',
                                         'identity': _ident(row),
                                         'payload': payload}],
                    'evidence': _ev(row), 'deps': deps,
                    'contract_versions': versions}
    return None
