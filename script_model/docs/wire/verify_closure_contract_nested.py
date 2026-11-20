# -*- coding: utf-8 -*-
"""verify_closure_contract_nested — 载荷嵌套键集/精确类型 + 类型敏感相等。

类型词表：str/int/bool/null/scalar(literal 允许的真标量)/hash/ptr/list/dict。
每个表示的载荷按冻结字段合同递归核验：对象键集必须精确相等，bool≠int、
1.0≠1（Python 的 True==1 不构成通过）。
"""
STR = 'str'
INT = 'int'
BOOL = 'bool'
NULL = 'null'
SCALAR = 'scalar'
HASH = 'hash'


def _nullable(spec):
    return ('oneof', [NULL, spec])


def _list(spec):
    return ('list', spec)


def _dict(mapping):
    return ('dict', mapping)


def _oneof(*specs):
    return ('oneof', list(specs))


ARG = _dict({'slot': INT, 'ptr': STR, 'value_kind': STR, 'literal': SCALAR})
REF = _dict({'key': STR, 'slot_ptr': STR})

SCHEMA = {
    'struct_slot': _dict({
        'node_kind': STR, 'child_keys': _list(STR), 'op': _nullable(STR),
        'literal': SCALAR, 'const_ref': _nullable(STR),
        'name': _nullable(STR)}),
    'identity_proof': _dict({
        'rule_id': STR, 'chain': _list(STR), 'recv_kind': STR}),
    'dep_record': _dict({
        'target': _dict({'ref_kind': STR, 'domain_id': _nullable(STR),
                         'primitive_id': _nullable(STR)}),
        'args': _list(ARG)}),
    'decl_slot': _dict({
        'role': STR, 'effect_binding': STR,
        'arg': _dict({'value_kind': STR, 'literal': SCALAR,
                      'const_ref': _nullable(STR), 'name': _nullable(STR),
                      'parent_struct': _nullable(REF)})}),
    'code_slot': _dict({
        'effect_type': STR, 'code': STR, 'code_class': STR,
        'assembly_ctx': _dict({'range': _nullable(STR),
                               'target_range': _nullable(STR),
                               'property_flags': _list(STR)})}),
    'handler_function': _dict({
        'definition': _dict({'path': STR, 'function': STR,
                             'script_sha256': HASH}),
        'params': _list(STR), 'body_domain_id': _nullable(STR)}),
    'value_expression': _dict({
        'expr_kind': STR, 'const_ref': _nullable(STR), 'name': STR,
        'parent_struct': REF, 'note': STR}),
    'limit_slot': _dict({
        'count': _oneof(INT, STR), 'code_expr': _nullable(_dict(
            {'ptr': STR, 'value_kind': STR, 'const_ref': _nullable(STR)})),
        'scope_flags': _list(STR)}),
    'duration_slot': _dict({
        'mask_members': _list(STR), 'count': _nullable(INT)}),
    'lifecycle_record': _dict({
        'creation': _dict({'call_ptr': STR, 'owner_kind': STR,
                           'origin': STR, 'lib_creation_ptr': _nullable(STR),
                           'source_candidates': _list(_dict(
                               {'ptr': STR, 'reason': STR,
                                'verdict': STR}))}),
        'assembly': _list(STR),
        'registration': _nullable(_dict({'arg_ptr': STR, 'call_ptr': STR,
                                         'receiver_kind': STR})),
        'runtime_context': _dict({'owner': STR, 'range': _nullable(STR),
                                  'lib_owner': _nullable(STR),
                                  'grant_refs': _list(STR)}),
        'source_ledger_refs': _list(_dict({'ledger_ptr': STR}))}),
    'atom_ref': _dict({
        'path': STR, 'site': STR, 'atom_type': STR, 'function': STR,
        'script_sha256': HASH, 'relation': STR}),
    'action_ref': _dict({
        'primitive_id': STR, 'args': _list(ARG), 'reason': NULL,
        'effect_note': STR}),
    'fidelity_report': _dict({
        'lua_inventory_sha256': HASH, 'v2_inventory_sha256': HASH,
        'correspondences': INT, 'mismatches': INT}),
    'domain_call_slot': _dict({
        'endpoint': STR, 'call_ptr': STR,
        'receiver': _dict({'kind': STR, 'ptr': _nullable(STR)}),
        'args': _list(_dict({'slot': INT, 'value_kind': STR,
                             'literal': SCALAR, 'ptr': _nullable(STR)})),
        'order': INT}),
}


def _is_scalar(value):
    return value is None or isinstance(value, (str, bool, int, float))


def _hash(value):
    return isinstance(value, str) and len(value) == 64 and \
        all(ch in '0123456789abcdef' for ch in value)


def _fits(value, spec):
    if isinstance(spec, str):
        if spec == STR:
            return isinstance(value, str)
        if spec == INT:
            return isinstance(value, int) and not isinstance(value, bool)
        if spec == BOOL:
            return isinstance(value, bool)
        if spec == NULL:
            return value is None
        if spec == HASH:
            return _hash(value)
        return _is_scalar(value)  # SCALAR：literal 允许的真标量
    kind, arg = spec
    if kind == 'list':
        return isinstance(value, list) and all(_fits(v, arg) for v in value)
    if kind == 'dict':
        return isinstance(value, dict) and set(value) == set(arg) and all(
            _fits(value[key], arg[key]) for key in arg)
    return isinstance(arg, list) and any(_fits(value, s) for s in arg)


def check_payload(kind, payload):
    """返回失败原因（None=通过）；未建模 kind 直接拒收。"""
    spec = SCHEMA.get(kind)
    if spec is None:
        return f'nested_unknown_kind:{kind}'
    return None if _fits(payload, spec) else f'payload_nested:{kind}'


def strict_eq(left, right):
    """类型敏感递归相等：bool≠int、int≠float。"""
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        return set(left) == set(right) and all(
            strict_eq(left[k], right[k]) for k in left)
    if isinstance(left, list):
        return len(left) == len(right) and all(
            strict_eq(a, b) for a, b in zip(left, right))
    return left == right
