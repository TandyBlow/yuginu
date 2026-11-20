# -*- coding: utf-8 -*-
"""verify_closure_common — 独立回放共用的小工具（零生产导入）。"""
WIRING = ('SetCondition', 'SetCost', 'SetTarget', 'SetOperation', 'SetValue',
          'SetReplaceCode', 'SetDeclareCost')
ASSEMBLY = {'SetType': 'effect_type', 'SetRange': 'range',
            'SetTargetRange': 'target_range', 'SetProperty': 'property'}
RECV_KINDS = {'Card', 'Effect', 'Group', 'Auxiliary', 'Table', 'EngineNS',
              'Player', 'Int'}
QUERY_CALLS = {'SelectMatchingCard', 'GetMatchingGroup',
               'GetMatchingGroupCount', 'IsExistingMatchingCard'}


def resolve(doc, ptr):
    cur = doc
    toks = ptr.lstrip('/').split('/')
    if toks and toks[0] == 'functions':
        if len(toks) < 2:
            return None
        cur, toks = doc['functions'][toks[1]], toks[2:]
    for tok in toks:
        tok = tok.replace('~1', '/').replace('~0', '~')
        cur = cur[int(tok)] if isinstance(cur, list) else cur[tok]
    return cur


def try_resolve(doc, ptr):
    try:
        return resolve(doc, ptr)
    except (KeyError, IndexError, TypeError, ValueError):
        return None


def body_of(doc, fn):
    return (doc.get('functions') or {}).get(fn, {}).get('body', {}) \
        .get('body', [])


def const_chain(node, out):
    if not isinstance(node, dict):
        return
    if node.get('node') == 'ConstRef':
        out.append(node.get('name'))
    elif node.get('node') == 'BinOp' and node.get('op') == '+':
        const_chain(node.get('lhs'), out)
        const_chain(node.get('rhs'), out)


def arg(node, i):
    args = node.get('args') or []
    return args[i] if len(args) > i else None


def handlername(node):
    if not isinstance(node, dict):
        return None
    if node.get('node') == 'Name':
        return node.get('id')
    if node.get('node') == 'Field' and (node.get('obj') or {}).get(
            'node') == 'Name':
        return f"{node['obj']['id']}.{node.get('name')}"
    return None


def value_fact(node):
    kind = (node or {}).get('node')
    if kind == 'Lit':
        return {'kind': 'lit', 'value': node.get('value')}
    if kind == 'ConstRef':
        return {'kind': 'const_ref', 'value': node.get('name')}
    if kind == 'Name':
        return {'kind': 'name', 'value': node.get('id')}
    return {'kind': 'expr', 'value': None}


def assembly_map(doc, fn):
    out = {}
    for stmt in body_of(doc, fn):
        expr = stmt.get('expr') if isinstance(stmt, dict) else None
        if not isinstance(expr, dict) or expr.get('node') != 'Invoke':
            continue
        method = expr.get('method')
        if method not in ASSEMBLY:
            continue
        var = (expr.get('obj') or {}).get('id')
        consts = []
        const_chain(arg(expr, 0), consts)
        slot = out.setdefault(var, {})
        if method == 'SetType':
            slot['effect_type'] = '+'.join(consts)
        elif method == 'SetTargetRange':
            slot['target_range'] = f'{consts[0]}|{consts[1]}' \
                if len(consts) >= 2 else None
        elif method == 'SetProperty':
            slot['property'] = consts
        else:
            slot['range'] = consts[0] if consts else None
    return out
