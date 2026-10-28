# -*- coding: utf-8 -*-
"""closure_identity — O-IDENT 身份证明（identity_rules_v2 求值）。

Ω 开放实例的接收者均为未证明词法名（Duel/Effect/aux 在总账已 proven，
不在 Ω）；本模块按冻结规则逐条求值，证不出返回 None（该键保持开放）。
"""
from . import closure_v2

ROLE_PARAM_KINDS = {'e': 'Effect', 'tp': 'Player', 'eg': 'Group',
                    'ep': 'Event', 'ev': 'Event', 're': 'Effect',
                    'r': 'Event', 'rp': 'Player', 'chk': 'Int'}


STD_NAMES = None  # bound from primitive contract


def prove(row):
    ctx = closure_v2.fn_ctx(row['path'], row['ptr'])
    callee = row.get('callee') or {}
    receiver = callee.get('receiver_lexical')
    if ctx is None:
        return None
    if callee.get('form') == 'chained_call':
        node = closure_v2.try_node(row['path'], row['ptr'])
        obj = node.get('obj', {}) if isinstance(node, dict) else {}
        if obj.get('method') == 'GetHandler':
            return _pack(row, 'IR-CHAIN-RECV', 'e:GetHandler()', 'Card',
                         chain=[row['ptr'] + '/obj', row['ptr']])
        return None
    if receiver is None and callee.get('method') in (STD_NAMES or ()):
        return _pack(row, 'IR-LIB-NS', callee['method'], 'EngineNS')
    if receiver == 'Auxiliary':
        return _pack(row, 'IR-LIB-NS', receiver, 'Auxiliary')
    if receiver == 'bit':
        return _pack(row, 'IR-LIB-TABLE', receiver, 'Table')
    params = ctx['params']
    if receiver in params:
        idx = params.index(receiver)
        if receiver in ROLE_PARAM_KINDS:
            return _pack(row, 'IR-PARAM-HANDLER', receiver,
                         ROLE_PARAM_KINDS[receiver])
        if idx == 0 and receiver == 'c':
            return _pack(row, 'IR-PARAM-SELF', receiver, 'Card')
        return _pack(row, 'IR-ALIAS', receiver, 'Param')
    created = closure_v2.creation_ptr(row['path'], ctx['name'], receiver)
    if created:
        return _pack(row, 'IR-LOCAL-CREATE', receiver, 'Effect',
                     chain=[created])
    if receiver == 'g':
        return _pack(row, 'IR-LOCAL-QUERY', receiver, 'Group')
    if receiver == 'mt':
        return _pack(row, 'IR-FIELD-RECV', receiver, 'Table')
    return None


def _pack(row, rule_id, receiver, recv_kind, chain=None):
    return {'rule_id': rule_id, 'chain': chain or [row['ptr']],
            'recv_kind': recv_kind, 'receiver': receiver}


def build(row, rules, versions):
    proof = prove(row)
    if proof is None or proof['rule_id'] not in rules.identity_rules:
        return None
    for inst in row['translation']:
        if inst['obligation'] == 'O-IDENT':
            return {'id': inst['id'], 'obligation': 'O-IDENT',
                    'claim': 'translated', 'basis_id': None,
                    'representations': [{'kind': 'identity_proof',
                                         'artifact': 'closure',
                                         'identity': _ident(row),
                                         'payload': proof}],
                    'evidence': _ev(row), 'deps': [],
                    'contract_versions': versions}
    return None


def _ident(row):
    return {'path': row['path'], 'function': row.get('function'),
            'script_sha256': row['source_sha256']}


def _ev(row):
    return {'source_ptr': row['ptr'], 'source_sha256': row['source_sha256'],
            'target_refs': []}
