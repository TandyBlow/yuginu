# -*- coding: utf-8 -*-
"""closure_handlers — handler 四角色与标量/函数值二分记录。

解析顺序：直接函数引用（Name/Field）→ 形参绑定（默认赋值/调用实参）
→ 标量/表达式（value_expression，带 ABI 绑定证据）。证不出=不提交。
"""
from . import closure_v2
from .closure_declarations import _arg, _arg_fact, _deps_for, _ev, _ident
from . import closure_handler_bind as hb
from .closure_identity import handler_ref

HANDLER_METHODS = ('SetCondition', 'SetCost', 'SetTarget', 'SetOperation')
VALUE_METHODS = ('SetValue',)


def handler_or_value(row, node, rules, versions):
    arg = _arg(node, 0)
    if arg is None:
        return None
    inst = next((i for i in row['translation']
                 if i['obligation'] == 'O-OPERATION'), None) or \
        next((i for i in row['translation']
              if i['obligation'] in ('O-CONDITION', 'O-COST', 'O-TARGET')),
             None)
    if inst is None:
        return None
    method = node.get('method')
    if arg.get('node') == 'FuncLit':
        return _value_record(row, node, inst, rules, versions,
                             'inline_function_literal')
    definition = hb.resolve(row, handler_ref(arg))
    bind_keys, note = [], None
    if definition is None and arg.get('node') == 'Name':
        params = closure_v2.doc(row['path'])['functions'][row['function']][
            'params']
        if arg.get('id') in params:
            index = params.index(arg['id'])
            ref, keys, note = hb.param_binding(row, row['function'],
                                             arg['id'], index)
            if method in HANDLER_METHODS:
                definition = hb.resolve(row, ref)
                bind_keys = [k for k in keys if k.endswith('#O-REPR-STRUCT')]
            elif method in VALUE_METHODS and ref is None:
                return _value_record(row, node, inst, rules, versions, note)
            else:
                return None
    if definition is not None:
        return _handler_record(row, inst, definition, bind_keys, versions)
    if method in VALUE_METHODS:
        return _value_record(row, node, inst, rules, versions, note)
    return None


def _handler_record(row, inst, definition, bind_keys, versions):
    payload = {'definition': {k: definition[k] for k in
                              ('path', 'function', 'script_sha256')},
               'params': list(definition['params']),
               'body_domain_id': definition['function']
               if definition['function'] in hb.DOMAIN_FNS else None}
    deps = [{'kind': 'instance', 'key': key, 'domain_ref': None,
             'primitive_id': None}
            for key in sorted(set(bind_keys) |
                              set(hb.body_keys(definition['path'],
                                             definition['function'])))]
    ref = {'path': definition['path'], 'artifact': 'closure',
           'key': f"{definition['path']}#/functions/"
                  f"{definition['function']}",
           'ptr': f"/functions/{definition['function']}",
           'sha256': definition['script_sha256']}
    evidence = _ev(row)
    evidence['target_refs'] = [ref]
    return _record(row, inst, 'handler_function', payload, deps, evidence,
                   versions)


def _value_record(row, node, inst, rules, versions, note):
    fact = _arg_fact(row, node, 0)
    if fact['value_kind'] == 'lit' or fact.get('parent_struct') is None:
        return None
    payload = {'expr_kind': fact['value_kind'], 'const_ref':
               fact['const_ref'], 'name': fact['name'],
               'parent_struct': fact['parent_struct'], 'note': note}
    return _record(row, inst, 'value_expression', payload,
                   _deps_for(fact), _ev(row), versions)


def _record(row, inst, kind, payload, deps, evidence, versions):
    return {'id': inst['id'], 'obligation': inst['obligation'],
            'claim': 'translated', 'basis_id': None,
            'representations': [{'kind': kind, 'artifact': 'closure',
                                 'identity': _ident(row),
                                 'payload': payload}],
            'evidence': evidence, 'deps': deps,
            'contract_versions': versions}
