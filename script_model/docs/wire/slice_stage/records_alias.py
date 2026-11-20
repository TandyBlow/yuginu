# -*- coding: utf-8 -*-
"""records_alias — `IR-ALIAS` / `IR-LOCAL-QUERY` 记录的接收者身份对账。

这两类记录之前只验到「链可定位」，本轮补上能由源码与合同判定的部分：

- `IR-ALIAS`（`recv_kind` 多为 `Param`）：链最后一环的接收者名字必须是**本函数声明过的
  名字**——参数，或函数内先绑定的局部名。判据是函数自身的参数表/局部表，不看运行时种类。
- `IR-LOCAL-QUERY`（`recv_kind` 多为 `Group`）：链头是该局部绑定的右值（一次查询调用）。
  被调终点若在合同里写明了返回角色（`return_roles`），就与记录声称的种类比对；合同没写
  的终点记 `endpoint_not_in_contract`，不猜（Q10 边界）。

合同只读 `primitive_contract.json`；其余全部来自源码独立解析。
"""
import json
import pathlib

from . import records_attr, records_content, records_scope

CONTRACT = pathlib.Path(__file__).resolve().parents[1] / 'closure_contract'

RETURN_ALIASES = {'Card': ('Card',), 'Group': ('Group',),
                  'Effect': ('Effect', 'Effect 对象'),
                  'Param': ('player', 'player 标量', 'int', 'bool')}

# 记录的接收者种类词 → 源码里应该看到的库/命名空间名。词表来自记录与合同签名里
# 出现的命名空间，映射本身在报告里写明，属于「解释记录词汇」，不是从生产答案反推期望。
NAMESPACE_BY_KIND = {'Auxiliary': {'Auxiliary', 'aux'},
                     'EngineNS': {'Duel', 'Effect', 'Card', 'Group'},
                     'Table': {'bit', 'table', 'string', 'math'}}


def primitive_returns():
    """合同条目 id / 被调名 → 返回角色文本（取 `return_roles`）。"""
    data = json.loads((CONTRACT / 'primitive_contract.json').read_text('utf-8'))
    out = {}
    for table in ('engine_endpoints', 'lib_domain_functions', 'lua_std_primitives',
                  'lib_refs_non_domain'):
        for entry in data.get(table) or []:
            role = entry.get('return_roles')
            if not role:
                continue
            out[entry.get('id')] = role
            sig = entry.get('sig') or entry.get('domain') or ''
            head = sig.split('(')[0].strip()
            name = head.split(':')[-1] if ':' in head else head
            if name:
                out.setdefault(name, role)
    return out


def _endpoint(node):
    if not isinstance(node, dict):
        return None
    if node.get('kind') == 'invoke':
        return node.get('method')
    if node.get('kind') == 'call':
        callee = node.get('callee') or {}
        if callee.get('kind') == 'field':
            obj = callee.get('obj') or {}
            if obj.get('kind') == 'name' and obj.get('name') in (
                    'Effect', 'Duel', 'Card', 'Group'):
                return f"{obj.get('name')}.{callee.get('name')}"
            return callee.get('name')
        if callee.get('kind') == 'name':
            return callee.get('name')
    return None


def _locate_all(chain, statements, top, functions):
    located = []
    for depth, link in enumerate(chain):
        parts = link.lstrip('/').split('/')
        if len(parts) == 2 and parts[0] == 'functions':
            node = functions.get(parts[1])
            if node is None:
                return None, ('function_missing_in_independent', depth, link)
            located.append(node)
            continue
        node, reason = records_content._locate(link, {'functions': functions,
                                                      'top': top})
        if node is None:
            return None, (reason, depth, link)
        located.append(node)
    return located, None


def _alias_receiver(node):
    """IR-ALIAS 的接收者：普通名字，或 `x.field(...)` 的基名 `x`。"""
    receiver = records_attr._receiver_name(node)
    if receiver is not None:
        return receiver
    if isinstance(node, dict) and node.get('kind') == 'call':
        callee = node.get('callee') or {}
        if callee.get('kind') in ('field', 'index'):
            return records_attr._receiver_name(callee.get('obj'))
    return None


def _shadowed(function_node, name):
    """名字是否被本函数的参数或局部绑定遮蔽（遮蔽了就不是全局/库名）。"""
    if function_node is None:
        return None
    if name in records_attr._param_names(function_node):
        return True
    return name in records_attr._local_names(function_node)


def _bare_callee(node):
    """调用节点的被调名；`bit.band` → ('bit', 'band')，`getmetatable` → (None, 'getmetatable')。"""
    if not isinstance(node, dict) or node.get('kind') != 'call':
        return None
    callee = node.get('callee') or {}
    if callee.get('kind') == 'field':
        obj = callee.get('obj') or {}
        if obj.get('kind') == 'name':
            return obj.get('name'), callee.get('name')
        return None
    if callee.get('kind') == 'name':
        return None, callee.get('name')
    return None


def check_alias(path, record, statements, top, functions, returns):
    payload = (record.get('representations') or [{}])[0].get('payload') or {}
    ptr = (record.get('evidence') or {}).get('source_ptr') or ''
    rule = payload.get('rule_id')
    chain = payload.get('chain') or []
    row = {'path': path, 'id': record.get('id'), 'obligation': 'O-IDENT',
           'ptr': ptr, 'rule_id': rule, 'recv_kind': payload.get('recv_kind')}
    if not chain:
        row['status'] = 'empty_chain'
        return row
    located, failure = _locate_all(chain, statements, top, functions)
    if located is None:
        row['status'], depth, link = failure
        row['failed_link'] = {'depth': depth, 'ptr': link}
        return row
    receiver = _alias_receiver(located[-1])
    row['receiver'] = receiver
    if rule == 'IR-ALIAS':
        function_node = located[0] if isinstance(located[0], dict) and             located[0].get('kind') in ('function_def', 'local_function') else None
        if function_node is None:
            row['status'] = 'rule_unchecked'
            row['reason'] = 'chain_head_not_a_function'
            return row
        param_names = records_scope.params(function_node)
        row['params'] = param_names
        if receiver is None:
            row['status'] = 'rule_unchecked'
            row['reason'] = 'receiver_not_a_name'
            return row
        target_line = located[-1].get('line') or 0
        row['target_line'] = target_line
        claimed = payload.get('recv_kind')
        if claimed == 'Param':
            # 声称「这个值来自函数参数」——这是来源断言，源码的参数表就能判，不需要引擎类型
            if receiver in param_names:
                row['status'] = 'agrees'
                row['grounding'] = 'parameter'
                row['value_proof'] = f'parameter {receiver}'
                return row
            bound = records_scope.binding(function_node, receiver, target_line)
            if bound is None:
                visible = records_scope.visible_locals(function_node, target_line)
                if receiver in visible:
                    row['status'] = 'receiver_grounded_only'
                    row['grounding'] = 'local'
                    row['reason'] = 'binding_ambiguous'
                    return row
                row['status'] = 'receiver_unbound'
                return row
            line, rhs = bound
            row['binding_line'] = line
            if (rhs or {}).get('kind') == 'name'                     and rhs.get('name') in param_names:
                row['status'] = 'agrees'
                row['grounding'] = 'local_alias_of_parameter'
                row['value_proof'] = f'parameter {rhs.get("name")}'
                return row
            if (rhs or {}).get('kind') in ('number', 'string', 'boolean',
                                           'nil', 'table'):
                row['status'] = 'recv_kind_differs'
                row['reason'] = 'alias_binding_is_a_literal'
                return row
            row['status'] = 'receiver_grounded_only'
            row['grounding'] = 'local'
            row['reason'] = 'alias_binding_kind_not_proven'
            return row
        if receiver in param_names:
            row['status'] = 'receiver_grounded_only'
            row['grounding'] = 'parameter'
            row['reason'] = 'parameter_kind_not_in_source'
            return row
        bound = records_scope.binding(function_node, receiver, target_line)
        if bound is None:
            visible = records_scope.visible_locals(function_node, target_line)
            if receiver in visible:
                row['status'] = 'receiver_grounded_only'
                row['grounding'] = 'local'
                row['reason'] = 'binding_ambiguous'
                return row
            row['status'] = 'receiver_unbound'
            return row
        line, rhs = bound
        endpoint = _endpoint(rhs)
        role = returns.get(endpoint) if endpoint else None
        row['binding_line'] = line
        row['binding_endpoint'] = endpoint
        row['contract_return_role'] = role
        if role is None:
            row['status'] = 'receiver_grounded_only'
            row['grounding'] = 'local'
            row['reason'] = 'binding_endpoint_not_in_contract'
            return row
        accepted = RETURN_ALIASES.get(claimed, (claimed,))
        if any(text and text in role for text in accepted if text):
            row['status'] = 'agrees'
            row['grounding'] = 'local_binding_contract_role'
            row['value_proof'] = role
            return row
        row['status'] = 'recv_kind_differs'
        return row
    if rule in ('IR-LIB-NS', 'IR-LIB-TABLE'):
        parts = ptr.lstrip('/').split('/')
        function_node = functions.get(parts[1]) if len(parts) > 1 else None
        base, name = _bare_callee(located[-1]) or (None, None)
        row['callee_base'] = base
        row['callee_name'] = name
        if name is None:
            row['status'] = 'rule_unchecked'
            row['reason'] = 'callee_not_a_simple_name'
            return row
        target = base if base is not None else name
        target_line = located[-1].get('line') or 0
        shadow = None if function_node is None else             records_scope.shadowed(function_node, target, target_line)
        row['shadowed'] = shadow
        if shadow is None:
            row['status'] = 'rule_unchecked'
            row['reason'] = 'enclosing_function_not_found'
            return row
        if shadow:
            row['status'] = 'receiver_kind_differs'
            return row
        claimed = payload.get('recv_kind')
        accepted = NAMESPACE_BY_KIND.get(claimed)
        row['accepted_names'] = sorted(accepted) if accepted else None
        if accepted is None:
            row['status'] = 'rule_unchecked'
            row['reason'] = 'recv_kind_not_in_namespace_table'
            return row
        if base is None:
            if claimed == 'EngineNS':
                row['status'] = 'agrees'
                row['grounding'] = 'global_function_unshadowed'
                return row
            row['status'] = 'receiver_kind_differs'
            return row
        if base in accepted:
            row['status'] = 'agrees'
            row['grounding'] = 'namespace_name_unshadowed'
            return row
        row['status'] = 'receiver_kind_differs'
        return row
    if rule == 'IR-CHAIN-RECV':
        head = located[0]
        endpoint = _endpoint(head)
        row['head_endpoint'] = endpoint
        role = returns.get(endpoint) if endpoint else None
        row['contract_return_role'] = role
        if role is None:
            row['status'] = 'endpoint_not_in_contract'
            return row
        claimed = payload.get('recv_kind')
        accepted = RETURN_ALIASES.get(claimed, (claimed,))
        if any(text and text in role for text in accepted if text):
            row['status'] = 'agrees'
            row['value_proof'] = role
            return row
        row['status'] = 'recv_kind_differs'
        return row
    # IR-LOCAL-QUERY：链头是绑定右值，按合同写明的返回角色比种类
    head = located[0]
    endpoint = _endpoint(head)
    row['head_endpoint'] = endpoint
    role = returns.get(endpoint) if endpoint else None
    row['contract_return_role'] = role
    if role is None:
        row['status'] = 'endpoint_not_in_contract'
        return row
    claimed = payload.get('recv_kind')
    accepted = RETURN_ALIASES.get(claimed, (claimed,))
    if any(text and text in role for text in accepted if text):
        row['status'] = 'agrees'
        return row
    row['status'] = 'recv_kind_differs'
    return row
