# -*- coding: utf-8 -*-
"""verify_closure_payloads — 结构/身份/依赖/声明四类载荷独立重推。

期望值由 expect 模块从冻结合同+V2+总账重新推导，逐字段比较；返回 None=
通过，否则返回原因码。
"""
from verify_closure_common import arg, try_resolve, value_fact
from verify_closure_contract_nested import strict_eq
from verify_closure_expect_identity import expected_identity_proof
from verify_closure_expect_more import (expected_decl_payload,
                                        expected_primitive)

CHECKS = {}
SLOT_KEYS = ('body', 'values', 'args', 'branches', 'orelse', 'cond', 'lhs',
             'rhs', 'expr', 'targets', 'obj', 'callee', 'method', 'op',
             'name', 'id', 'value')
RECV_KINDS = {'Card', 'Effect', 'Group', 'Auxiliary', 'Table', 'EngineNS',
              'Player', 'Int'}


def check(fn):
    CHECKS[fn.__name__] = fn
    return fn


@check
def struct_slot(payload, ctx):
    node = ctx['node']
    kind = node.get('node')
    want = {'node_kind': kind,
            'child_keys': [k for k in node if k in SLOT_KEYS],
            'op': node.get('op'),
            'literal': node.get('value') if kind == 'Lit' else None,
            'const_ref': node.get('name') if kind == 'ConstRef' else None,
            'name': node.get('id') or node.get('method') or node.get('name')}
    if not strict_eq(payload, want):
        return 'struct_payload'
    return None


@check
def identity_proof(payload, ctx):
    if payload.get('rule_id') not in ctx['rules']:
        return 'identity_rule_unknown'
    if payload.get('recv_kind') not in RECV_KINDS:
        return 'identity_recv_kind'
    chain = payload.get('chain') or []
    if not chain:
        return 'identity_chain_empty'
    for ptr in chain:
        if not isinstance(ptr, str) or try_resolve(ctx['doc'], ptr) is None:
            return 'identity_chain_unresolved'
    expected = expected_identity_proof(ctx['record'], ctx['node'])
    if expected is None:
        return 'identity_rule_mismatch'
    if payload.get('rule_id') != expected['rule_id'] or \
            payload.get('recv_kind') != expected['recv_kind']:
        return 'identity_rule_mismatch'
    if not expected['chain'](chain):
        return 'identity_chain_shape'
    return None


@check
def dep_record(payload, ctx):
    entry, ref_kind = expected_primitive(ctx['node'])
    target = payload.get('target') or {}
    if entry is None:
        return 'dep_no_primitive'
    if target.get('ref_kind') != ref_kind:
        return 'dep_ref_kind'
    if ref_kind == 'primitive':
        if target.get('primitive_id') != entry['id'] or \
                target.get('domain_id') is not None:
            return 'dep_primitive_mismatch'
    else:
        if target.get('domain_id') != entry.get('domain') or \
                target.get('primitive_id') is not None:
            return 'dep_domain_mismatch'
    node = ctx['node']
    facts = payload.get('args') or []
    if len(facts) != len(node.get('args') or []):
        return 'dep_arg_count'
    for i, fact in enumerate(facts):
        if fact.get('slot') != i or \
                fact.get('ptr') != f"{ctx['ptr']}/args/{i}":
            return 'dep_arg_slot'
        want = value_fact(arg(node, i))
        if fact.get('value_kind') != want['kind'] or \
                fact.get('literal') != want['value']:
            return 'dep_arg_fact'
    return None


@check
def decl_slot(payload, ctx):
    if ctx['row'] is None:
        return 'decl_row_missing'
    expected = expected_decl_payload(ctx['record'], ctx['node'])
    if expected is None:
        return 'decl_source_unresolved'
    if not strict_eq(payload, expected):
        return 'decl_payload'
    return None


SKIP = {'fidelity_report'}


def _install_handlers():
    from verify_closure_payload_handlers import CHECKS as more
    CHECKS.update(more)


_install_handlers()


def check(kind, payload, ctx):
    if kind in SKIP:
        return None
    fn = CHECKS.get(kind)
    if fn is None:
        return 'unknown_representation_kind'
    return fn(payload, ctx)
