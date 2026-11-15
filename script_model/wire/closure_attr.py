# -*- coding: utf-8 -*-
"""closure_attr — 未认领实例的**诊断归因**（假设分类，不是闭合判据）。

边界：这里只为「构造器为什么没交记录」给出第一因标签，用于把缺口分成
「合同范围外」（改合同才可能闭合）与「实现适用面」（可在合同内修好）两类。
标签由构造器前置条件逐条复现得出；不做闭合声明，不写产物到合同格式。
"""
from . import (closure_attr_src as src, closure_declarations as decl,
               closure_handler_bind as hb, closure_identity,
               closure_lifecycle as life, closure_v2)

HANDLER_OBS = ('O-CONDITION', 'O-COST', 'O-TARGET', 'O-OPERATION')
_ACTIVE = {'endpoints': set()}


def _arg(node, i=0):
    args = node.get('args') or []
    return args[i] if len(args) > i else None


def _params(row):
    doc = closure_v2.doc(row['path']) or {}
    fndef = doc.get('functions', {}).get(row.get('function')) or {}
    return fndef.get('params') or []


def _decl(method, rules):
    if rules.set_role(method) is None:
        return 'role_not_in_SET_ROLE'
    return 'decl_slot_other'


def _trigger(row, node, index, rules):
    arg = _arg(node)
    if not (isinstance(arg, dict) and arg.get('node') == 'ConstRef'):
        return 'code_arg_not_const'
    var = (row.get('callee') or {}).get('receiver_lexical')
    effect_type = None
    for (path, ptr), other in index.items():
        if path != row['path'] or other.get('function') != row['function']:
            continue
        callee = other.get('callee') or {}
        if callee.get('receiver_lexical') != var or \
                callee.get('method') != 'SetType':
            continue
        consts = []
        decl._const_chain(_arg(closure_v2.try_node(path, ptr)), consts)
        effect_type = '+'.join(consts)
    if effect_type is None:
        label = src.value_label(src.assignment(row, row['function'], var),
                                _ACTIVE['endpoints'])
        return 'effect_var_cloned' if label == 'clone_chain' else \
            'settype_missing'
    if rules.code_class(effect_type, arg.get('name')) is None:
        return 'code_not_in_roster'
    return 'code_slot_other'


def _handler(row, node, method):
    arg = _arg(node)
    if arg is None:
        return 'no_arg'
    kind = arg.get('node')
    if method == 'SetValue' and kind == 'Lit':
        return 'value_literal_unsupported'
    ref = closure_identity.handler_ref(arg)
    if ref is None:
        return 'arg_not_handler_ref'
    params = _params(row)
    if kind == 'Name' and arg.get('id') in params:
        index = params.index(arg.get('id'))
        bound, _keys, _note = hb.param_binding(row, row['function'],
                                               arg.get('id'), index)
        if bound is None:
            return 'param_binding_ambiguous'
        if hb.resolve(row, bound) is None:
            return 'param_ref_unresolvable'
        return 'param_ok_but_no_record'
    if hb.resolve(row, ref) is not None:
        return 'handler_ok_but_no_record'
    if ref.startswith('Auxiliary.'):
        return 'auxiliary_fn_missing'
    if '.' in ref:
        return 'handler_ns_out_of_contract'
    return 'handler_definition_missing'


def _lifecycle(row, node, index):
    ledger_ptr = row['ptr'] if row['ptr'].startswith('/effects/') else None
    work = dict(row)
    if ledger_ptr:
        var, _, scope = (node.get('node_id') or '').partition('@')
        fn = None
        if scope:
            fn = next((n for n in closure_v2.doc(row['path'])['functions']
                       if n.endswith('.' + scope) or n == scope), None)
        else:
            fn = life._fn_of_creation(row['path'], node.get('creation'), index)
        if fn is None:
            return 'effect_scope_unresolved'
        work['function'] = fn
    else:
        var = life._effect_var(row, node)
        if not var:
            return 'no_effect_var'
    fn = work['function']
    if closure_v2.creation_ptr(row['path'], fn, var) is None:
        label = src.value_label(src.assignment(row, fn, var),
                                _ACTIVE['endpoints'])
        return 'effect_var_cloned' if label == 'clone_chain' else \
            'no_creation_ptr'
    assembly, registered = 0, False
    for (path, ptr), other in index.items():
        if path != row['path'] or other.get('function') != fn:
            continue
        callee = other.get('callee') or {}
        method = callee.get('method')
        if method in life.DECL_METHODS and \
                callee.get('receiver_lexical') == var:
            assembly += 1
        if method == 'RegisterEffect':
            other_node = closure_v2.try_node(path, ptr)
            first = (other_node.get('args') or [{}])[0] if other_node else {}
            if first.get('id') == var:
                registered = True
    if not assembly:
        return 'no_assembly_in_scope'
    if not registered:
        return 'no_register_effect_in_scope'
    return 'lifecycle_other'


def _identity(row, rules):
    proof = closure_identity.prove(row)
    if proof is not None:
        if proof['rule_id'] not in rules.identity_rules:
            return 'rule_not_in_contract'
        return 'proof_ok_but_no_record'
    if closure_v2.fn_ctx(row['path'], row['ptr']) is None:
        return 'no_fn_context'
    receiver = (row.get('callee') or {}).get('receiver_lexical')
    if receiver is None:
        return 'no_receiver'
    if receiver in _params(row):
        if receiver == 'c':
            return 'self_param_no_call_site'
        if receiver in closure_identity.ROLE_PARAM_KINDS:
            return 'role_param_without_wiring'
        return 'param_not_in_role_table'
    if closure_v2.creation_ptr(row['path'], row['function'], receiver):
        return 'created_but_unproven'
    label = src.value_label(src.assignment(row, row['function'], receiver),
                            _ACTIVE['endpoints'])
    if label == 'clone_chain':
        return 'clone_chain'
    if label == 'method_not_in_contract':
        return 'query_not_in_contract'
    return 'local_alias_unbound'


def _dep(row):
    if (row.get('callee') or {}).get('method') is None:
        return 'no_static_method'
    return 'endpoint_not_in_contract'


def _scalar(obligation, node):
    if obligation == 'O-LIMIT':
        arg = _arg(node)
        return 'count_not_literal' if not (isinstance(arg, dict) and
                                           arg.get('node') == 'Lit') \
            else 'limit_other'
    members = []
    decl._const_chain(_arg(node), members)
    return 'mask_not_const_chain' if not members else 'duration_other'


def classify(row, inst, rules, index):
    """未认领实例的第一因标签（诊断用，不构成闭合声明）。"""
    if not _ACTIVE['endpoints']:
        _ACTIVE['endpoints'] = src.endpoint_methods(rules)
    obligation = inst['obligation']
    node = closure_v2.try_node(row['path'], row['ptr'])
    if not isinstance(node, dict):
        return 'v2_node_missing'
    method = (row.get('callee') or {}).get('method')
    if obligation == 'O-DECL-ATTR':
        return _decl(method, rules)
    if obligation == 'O-TRIGGER':
        return _trigger(row, node, index, rules)
    if obligation in HANDLER_OBS:
        return _handler(row, node, method)
    if obligation == 'O-REG':
        return _lifecycle(row, node, index)
    if obligation == 'O-IDENT':
        return _identity(row, rules)
    if obligation == 'O-DEP':
        return _dep(row)
    if obligation == 'O-ACTION':
        return 'action_not_wired'
    if obligation in ('O-LIMIT', 'O-DURATION'):
        return _scalar(obligation, node)
    return 'unclassified'
