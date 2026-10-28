# -*- coding: utf-8 -*-
"""verify_closure_payload_handlers — 码/处理器/限制/时长/生命周期/动作重推。"""
from verify_closure_common import arg, assembly_map, const_chain, value_fact
from verify_closure_contract_nested import strict_eq
from verify_closure_expect import row_of
from verify_closure_expect_deps import expected_handler, expected_refs
from verify_closure_expect_more import (expected_lifecycle,
                                        expected_primitive,
                                        expected_value_expression)

CHECKS = {}


def check(fn):
    CHECKS[fn.__name__] = fn
    return fn


@check
def code_slot(payload, ctx):
    node = ctx['node']
    c0 = arg(node, 0)
    if not isinstance(c0, dict) or c0.get('node') != 'ConstRef':
        return 'code_src'
    var = (node.get('obj') or {}).get('id')
    asm = assembly_map(ctx['doc'], ctx['fn']).get(var, {})
    want = {'effect_type': asm.get('effect_type'), 'code': c0.get('name'),
            'code_class': ctx['codes'].get((asm.get('effect_type'),
                                            c0.get('name'))),
            'assembly_ctx': {'range': asm.get('range'),
                             'target_range': asm.get('target_range'),
                             'property_flags': asm.get('property') or []}}
    if want['code_class'] is None or not strict_eq(payload, want):
        return 'code_payload'
    return None


@check
def handler_function(payload, ctx):
    expected = expected_handler(ctx['record'], ctx['node'])
    if expected is None:
        return 'handler_unresolved'
    want = {k: expected[k] for k in ('definition', 'params',
                                     'body_domain_id')}
    if not strict_eq(payload, want):
        return 'handler_payload'
    path, ptr, _row = row_of(ctx['record'])
    refs = expected_refs(ctx['record'], payload)
    if (ctx['record'].get('evidence') or {}).get('target_refs') != refs:
        return 'handler_refs'
    return None


@check
def value_expression(payload, ctx):
    expected = expected_value_expression(ctx['record'], ctx['node'])
    if expected is None:
        return 'valueexpr_source_unresolved'
    if not strict_eq(payload, expected):
        return 'valueexpr_payload'
    return None


@check
def limit_slot(payload, ctx):
    node = ctx['node']
    c0, c1 = arg(node, 0), arg(node, 1)
    if not isinstance(c0, dict) or c0.get('node') != 'Lit':
        return 'limit_count_src'
    if not strict_eq(payload.get('count'), c0.get('value')):
        return 'limit_count'
    consts = []
    if c1 is not None:
        const_chain(c1, consts)
    if payload.get('scope_flags') != [c for c in consts
                                      if c.startswith('EFFECT_COUNT_CODE')]:
        return 'limit_scope'
    code_expr = payload.get('code_expr')
    if c1 is None:
        return None if code_expr is None else 'limit_code_expr'
    if not isinstance(code_expr, dict) or \
            code_expr.get('ptr') != f"{ctx['ptr']}/args/1":
        return 'limit_code_ptr'
    if (code_expr.get('value_kind') == 'const_ref') != (
            isinstance(c1, dict) and c1.get('node') == 'ConstRef'):
        return 'limit_code_kind'
    return None


@check
def duration_slot(payload, ctx):
    members = []
    const_chain(arg(ctx['node'], 0), members)
    count = arg(ctx['node'], 1)
    want = {'mask_members': members,
            'count': count.get('value') if isinstance(count, dict) else None}
    return None if strict_eq(payload, want) else 'duration_payload'


@check
def lifecycle_record(payload, ctx):
    expected = expected_lifecycle(ctx['record'])
    if expected is None:
        return 'lifecycle_unresolved'
    if not strict_eq(payload, expected):
        return 'lifecycle_payload'
    return None


@check
def atom_ref(payload, ctx):
    hit = ctx['v8'].get((ctx['path'], ctx['ptr']))
    if hit is None:
        return 'atom_missing'
    if payload.get('atom_type') != hit.get('atom_type') or \
            payload.get('function') != hit.get('function') or \
            payload.get('script_sha256') != hit.get('script_sha256'):
        return 'atom_identity'
    return None


@check
def action_ref(payload, ctx):
    entry, ref_kind = expected_primitive(ctx['node'])
    if entry is None or ref_kind != 'primitive':
        return 'action_primitive_unknown'
    if payload.get('primitive_id') != entry['id']:
        return 'action_primitive_mismatch'
    if payload.get('reason') is not None:
        return 'action_reason'
    if payload.get('effect_note') != entry.get('rw'):
        return 'action_effect_note'
    args = payload.get('args') or []
    source_args = ctx['node'].get('args') or []
    if not isinstance(args, list) or len(args) != len(source_args):
        return 'action_arg_count'
    for i, fact in enumerate(args):
        fact_value = value_fact(arg(ctx['node'], i))
        want = {'slot': i, 'ptr': f"{ctx['ptr']}/args/{i}",
                'value_kind': fact_value['kind'],
                'literal': fact_value['value']}
        if not isinstance(fact, dict) or set(fact) != set(want):
            return 'action_arg_keys'
        if not strict_eq(fact, want):
            return 'action_arg_fact'
    slots = [fact['slot'] for fact in args]
    if slots != sorted(slots) or len(set(slots)) != len(slots):
        return 'action_arg_slots'
    return None
