# -*- coding: utf-8 -*-
"""verify_closure_payload_handlers — 码/处理器/限制/时长/生命周期/动作重推。"""
from verify_closure_common import (arg, assembly_map, const_chain,
                                   try_resolve, value_fact)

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
    if want['code_class'] is None or payload != want:
        return 'code_payload'
    return None


@check
def handler_function(payload, ctx):
    definition = payload.get('definition') or {}
    fn = definition.get('function')
    path = definition.get('path')
    doc = ctx['doc'] if path == ctx['path'] else ctx['doc_at'](path)
    fndef = (doc or {}).get('functions', {}).get(fn)
    if fndef is None:
        return 'handler_unresolved'
    if payload.get('params') != fndef.get('params'):
        return 'handler_params'
    if definition.get('script_sha256') != ctx['sha_of'](path):
        return 'handler_sha'
    if payload.get('body_domain_id') is not None and \
            payload['body_domain_id'] not in ctx['domains']:
        return 'handler_domain'
    return None


@check
def value_expression(payload, ctx):
    want = value_fact(arg(ctx['node'], 0))
    if want['kind'] not in ('const_ref', 'name', 'expr'):
        return 'valueexpr_src'
    if payload.get('expr_kind') != want['kind']:
        return 'valueexpr_kind'
    parent = payload.get('parent_struct') or {}
    if parent.get('key') and parent['key'] not in ctx['omega']:
        return 'valueexpr_parent'
    return None


@check
def limit_slot(payload, ctx):
    node = ctx['node']
    c0, c1 = arg(node, 0), arg(node, 1)
    if not isinstance(c0, dict) or c0.get('node') != 'Lit':
        return 'limit_count_src'
    if payload.get('count') != c0.get('value'):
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
    return None if payload == want else 'duration_payload'


@check
def lifecycle_record(payload, ctx):
    doc = ctx['doc']
    creation = payload.get('creation') or {}
    target = try_resolve(doc, creation.get('call_ptr') or '')
    if not isinstance(target, dict) or \
            (target.get('callee') or {}).get('name') != 'CreateEffect':
        return 'lifecycle_creation'
    if not payload.get('assembly'):
        return 'lifecycle_assembly_empty'
    for key in payload['assembly']:
        if key not in ctx['omega']:
            return 'lifecycle_assembly_key'
    reg = payload.get('registration') or {}
    call = try_resolve(doc, reg.get('call_ptr') or '')
    if not isinstance(call, dict) or call.get('method') != 'RegisterEffect':
        return 'lifecycle_registration'
    owner = (payload.get('runtime_context') or {}).get('owner')
    if owner != (arg(call, 0) or {}).get('id'):
        return 'lifecycle_owner'
    if reg.get('arg_ptr') != reg.get('call_ptr', '') + '/args/0':
        return 'lifecycle_arg_ptr'
    if len(creation.get('source_candidates') or []) < 1:
        return 'lifecycle_candidates'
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
    if payload.get('primitive_id') not in ctx['primitive_ids']:
        return 'action_primitive_unknown'
    args = payload.get('args') or []
    if len(args) != len(ctx['node'].get('args') or []):
        return 'action_arg_count'
    for i, fact in enumerate(args):
        want = value_fact(arg(ctx['node'], i))
        if fact.get('value_kind') != want['kind'] or \
                fact.get('literal') != want['value']:
            return 'action_arg_fact'
    return None
