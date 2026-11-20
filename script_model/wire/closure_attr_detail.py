# -*- coding: utf-8 -*-
"""closure_attr_detail — 归因标签之下的第二层枚举（给裁定选项表用）。

只做枚举：把「合同外方法」「码册外码」「未 wired 动作」等按具体名字计数，
让每个裁定项能回答「加了这一条，能闭合多少位点」。不做闭合声明。
"""
from . import closure_attr_src as src, closure_v2


def _callee(row):
    return row.get('callee') or {}


def _node(row):
    node = closure_v2.try_node(row['path'], row['ptr'])
    return node if isinstance(node, dict) else {}


def _arg(node, i=0):
    args = node.get('args') or []
    return args[i] if len(args) > i else None


def detail(row, inst, index, cause):
    """(名字, 位置上下文) —— 第二层枚举键；无更细信息时回落到标签。"""
    obligation = inst['obligation']
    callee = _callee(row)
    method = callee.get('method')
    node = _node(row)
    if cause == 'code_not_in_roster':
        var = callee.get('receiver_lexical')
        effect_type = src.effect_type_of(row, index, var) or '?'
        code = (_arg(node) or {}).get('name') or '?'
        return f'{effect_type}|{code}'
    if cause == 'endpoint_not_in_contract':
        return method or f"<{callee.get('form') or 'call'}>"
    if cause == 'action_not_wired':
        return method or f"<{callee.get('form') or 'call'}>"
    if cause in ('query_not_in_contract', 'clone_chain',
                 'local_alias_unbound', 'created_but_unproven'):
        receiver = callee.get('receiver_lexical')
        value = src.assignment(row, row.get('function'), receiver) \
            if receiver else None
        if isinstance(value, dict):
            return (value.get('method') or
                    (value.get('callee') or {}).get('name') or 'value')
        return 'value'
    if cause == 'handler_ns_out_of_contract':
        from .closure_identity import handler_ref
        return handler_ref(_arg(node)) or '?'
    if cause == 'role_not_in_SET_ROLE':
        return method or '?'
    if cause in ('param_not_in_role_table', 'role_param_without_wiring',
                 'self_param_no_call_site'):
        receiver = callee.get('receiver_lexical')
        return f'{receiver}:{row.get("function", "").split(".")[-1]}'
    if cause in ('count_not_literal', 'mask_not_const_chain',
                 'value_literal_unsupported'):
        arg = _arg(node)
        return (arg or {}).get('node') or 'no_arg'
    if cause == 'arg_not_handler_ref':
        arg = _arg(node)
        return f'{(arg or {}).get("node") or "no_arg"}:{method}'
    if cause in ('no_creation_ptr', 'no_effect_var',
                 'no_register_effect_in_scope', 'no_assembly_in_scope',
                 'effect_scope_unresolved'):
        value = src.assignment(row, row.get('function'),
                               (callee.get('receiver_lexical') or ''))
        if isinstance(value, dict):
            return (value.get('node') or 'value')
        return method or 'no_value'
    if cause == 'code_arg_not_const':
        arg = _arg(node) or {}
        return '{}:{}'.format(arg.get('node') or 'no_arg',
                              arg.get('name') or arg.get('id') or '')
    if cause == 'no_static_method':
        return callee.get('form') or 'call'
    if cause == 'no_receiver':
        return callee.get('method') or 'bare'
    return 'n/a'
