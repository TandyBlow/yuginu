# -*- coding: utf-8 -*-
"""closure_attr_src — 归因用的取值来源判定（赋值右值形态/合同方法集）。

与构造器共用同一遍历口径（closure_handler_bind._walk），只回答「这个变量
是怎么来的」，不参与任何闭合判定。
"""
from . import closure_declarations as decl, closure_handler_bind as hb,     closure_v2

_ENDPOINTS = {}


def endpoint_methods(rules):
    """合同 primitive 里的 bare 方法名集合（用于判「合同外方法」）。"""
    cached = _ENDPOINTS.get(id(rules))
    if cached is None:
        from .closure_rules import method_of
        cached = {method_of(entry['sig'])
                  for entry in rules.primitives.get('engine_endpoints', [])}
        _ENDPOINTS[id(rules)] = cached
    return cached


def assignment(row, fn, var):
    """某函数内变量 var 的首个赋值右值；没有则 None。"""
    doc = closure_v2.doc(row['path']) or {}
    fndef = doc.get('functions', {}).get(fn) or {}
    for stmt, _ptr in hb._walk(fndef.get('body', {}).get('body', []),
                               f'/functions/{fn}/body/body'):
        if stmt.get('node') not in ('Assign', 'LocalAssign'):
            continue
        targets = [t.get('id') for t in stmt.get('targets', [])
                   if isinstance(t, dict)]
        values = stmt.get('values', [])
        if var in targets and values:
            return values[0]
    return None


def value_label(node, endpoints):
    """右值来源：clone_chain / method_not_in_contract / None（合同内或无）。"""
    if not isinstance(node, dict):
        return None
    kind = node.get('node')
    if kind == 'Invoke':
        method = node.get('method')
        if method == 'Clone':
            return 'clone_chain'
        if method in endpoints:
            return None
        return 'method_not_in_contract'
    if kind == 'Call':
        name = (node.get('callee') or {}).get('name')
        if name in endpoints:
            return None
        return 'method_not_in_contract' if name else None
    return None


def effect_type_of(row, index, var):
    """同一函数、同一绑定内该效果对象的 SetType 组合（'A+B'），没有则 None。"""
    effect_type = None
    type_span = None
    spans = decl._binding_spans(row['path'], row['function'], var, index)
    for (path, ptr), other in index.items():
        if path != row['path'] or other.get('function') != row['function']:
            continue
        callee = other.get('callee') or {}
        if callee.get('receiver_lexical') != var                 or callee.get('method') != 'SetType':
            continue
        if not decl._same_binding(row, other, path, row['function'], var, spans):
            continue
        node = closure_v2.try_node(path, ptr) or {}
        consts = []
        decl._const_chain((node.get('args') or [None])[0], consts)
        span = decl._span(other)
        if type_span is None or span >= type_span:
            effect_type = '+'.join(consts)
            type_span = span
    return effect_type
