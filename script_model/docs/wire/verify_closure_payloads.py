# -*- coding: utf-8 -*-
"""verify_closure_payloads — 结构/身份/依赖/声明四类载荷独立重推。

每个检查只吃冻结合同 + V2 文档 + 冻结总账行，自己重算期望值再与记录
逐字段比对；返回 None=通过，否则返回原因码。
"""
from verify_closure_common import (WIRING, arg, handlername, try_resolve,
                                   value_fact)

CHECKS = {}


def check(fn):
    CHECKS[fn.__name__] = fn
    return fn


@check
def struct_slot(payload, ctx):
    node = ctx['node']
    kind = node.get('node')
    if payload.get('node_kind') != kind:
        return 'struct_kind'
    if payload.get('op') != node.get('op'):
        return 'struct_op'
    literal = node.get('value') if kind == 'Lit' else None
    if payload.get('literal') != literal:
        return 'struct_literal'
    const_ref = node.get('name') if kind == 'ConstRef' else None
    if payload.get('const_ref') != const_ref:
        return 'struct_const_ref'
    want = node.get('id') or node.get('method') or node.get('name')
    if payload.get('name') != want:
        return 'struct_name'
    return None


@check
def identity_proof(payload, ctx):
    from verify_closure_common import RECV_KINDS, QUERY_CALLS
    if payload.get('rule_id') not in ctx['rules']:
        return 'identity_rule_unknown'
    if payload.get('recv_kind') not in RECV_KINDS:
        return 'identity_recv_kind'
    chain = payload.get('chain') or []
    if not chain:
        return 'identity_chain_empty'
    for ptr in chain:
        if try_resolve(ctx['doc'], ptr) is None:
            return 'identity_chain_unresolved'
    rule = payload['rule_id']
    node = ctx['node']
    if rule == 'IR-CHAIN-RECV':
        if (node.get('obj') or {}).get('method') != 'GetHandler':
            return 'identity_chain_recv_src'
    if rule == 'IR-PARAM-HANDLER':
        wiring = try_resolve(ctx['doc'], chain[1]) if len(chain) > 1 else None
        if not isinstance(wiring, dict) or \
                wiring.get('method') not in WIRING:
            return 'identity_handler_wiring'
        ref = handlername(arg(wiring, 0)) or ''
        fn_name = ctx['ptr'].split('/')[2]
        if not chain[0].endswith('/' + fn_name):
            return 'identity_handler_scope'
        if ref.split('.')[-1] != fn_name.split('.')[-1]:
            return 'identity_handler_target'
    if rule == 'IR-LOCAL-CREATE':
        target = try_resolve(ctx['doc'], chain[0])
        if not isinstance(target, dict) or \
                (target.get('callee') or {}).get('name') != 'CreateEffect':
            return 'identity_create_src'
    if rule == 'IR-LOCAL-QUERY':
        target = try_resolve(ctx['doc'], chain[0])
        callee = (target or {}).get('callee') or {}
        if callee.get('name') not in QUERY_CALLS:
            return 'identity_query_src'
    if rule == 'IR-LIB-NS' and payload['recv_kind'] not in (
            'Auxiliary', 'EngineNS'):
        return 'identity_ns_kind'
    if rule == 'IR-LIB-TABLE' and payload['recv_kind'] != 'Table':
        return 'identity_table_kind'
    if rule == 'IR-FIELD-RECV' and payload['recv_kind'] != 'Table':
        return 'identity_field_kind'
    if rule == 'IR-PARAM-SELF' and payload['recv_kind'] != 'Card':
        return 'identity_self_kind'
    return None


@check
def dep_record(payload, ctx):
    target = payload.get('target') or {}
    if target.get('ref_kind') == 'primitive':
        if target.get('primitive_id') not in ctx['primitive_ids']:
            return 'dep_primitive_unknown'
    elif target.get('ref_kind') == 'function_domain':
        if target.get('domain_id') not in ctx['domains']:
            return 'dep_domain_unknown'
    else:
        return 'dep_ref_kind'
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
    row = ctx['row']
    if row is None:
        return 'decl_row_missing'
    if payload.get('role') not in (row.get('roles') or []):
        return 'decl_role'
    fact = payload.get('arg') or {}
    want = value_fact(arg(ctx['node'], 0))
    if fact.get('value_kind') != want['kind']:
        return 'decl_arg_kind'
    if want['kind'] == 'lit':
        if fact.get('literal') != want['value'] or \
                fact.get('parent_struct') is not None:
            return 'decl_arg_literal'
        return None
    parent = fact.get('parent_struct') or {}
    if not parent.get('key') or \
            not parent.get('key').endswith('#O-REPR-STRUCT'):
        return 'decl_parent_form'
    if parent.get('key') not in ctx['omega']:
        return 'decl_parent_key'
    if parent.get('slot_ptr') != f"{ctx['ptr']}/args/0":
        return 'decl_parent_slot'
    return None


def _install_handlers():
    from verify_closure_payload_handlers import CHECKS as more
    CHECKS.update(more)


_install_handlers()


SKIP = {'fidelity_report'}


def check(kind, payload, ctx):
    if kind in SKIP:
        return None
    fn = CHECKS.get(kind)
    if fn is None:
        return 'unknown_representation_kind'
    return fn(payload, ctx)
