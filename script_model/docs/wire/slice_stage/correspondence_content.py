# -*- coding: utf-8 -*-
"""correspondence_content — 切片 S 的内容判据（C6–C8）。

只在 `correspondence=proven` 上调用：此时账本行已经确定是这次调用，才读它的键与记录。
"""
STRUCT_CHILD_KEYS = ['obj', 'method', 'args']


def _num_eq(left, right):
    if isinstance(left, (int, float)) and isinstance(right, (int, float)) \
            and not isinstance(left, bool) and not isinstance(right, bool):
        return float(left) == float(right)
    return left == right


def _struct_record(call, row, records, sha, exits):
    """C6/C7：从账本行取唯一键，再取交付里同 id 的记录并核对结构载荷。"""
    entries = [item for item in row.get('translation') or []
               if item.get('obligation') == 'O-REPR-STRUCT']
    if not entries:
        exits.append('C6_key_absent')
        return 'failed'
    if len(entries) > 1:
        exits.append('C6_key_multiple')
        return 'failed'
    matches = [rec for rec in records if rec.get('id') == entries[0].get('id')]
    if not matches:
        exits.append('C6_record_absent')
        return 'failed'
    if len(matches) > 1:
        exits.append('C6_record_multiple')
        return 'failed'
    record = matches[0]
    failed = False
    if record.get('obligation') != 'O-REPR-STRUCT':
        exits.append('C6_record_obligation_mismatch')
        failed = True
    evidence = record.get('evidence') or {}
    if evidence.get('source_ptr') != call['ptr']:
        exits.append('C6_record_ptr_mismatch')
        failed = True
    if evidence.get('source_sha256') != sha:
        exits.append('C6_record_sha_mismatch')
        failed = True
    reps = record.get('representations') or []
    if len(reps) != 1:
        exits.append('C7_representation_count')
        return 'failed'
    if reps[0].get('kind') != 'struct_slot':
        exits.append('C7_representation_kind')
        return 'failed'
    payload = reps[0].get('payload') or {}
    if payload.get('node_kind') != 'Invoke':
        exits.append('C7_struct_node_kind')
        failed = True
    if payload.get('name') != call['method']:
        exits.append('C7_struct_name')
        failed = True
    if payload.get('child_keys') != STRUCT_CHILD_KEYS:
        exits.append('C7_struct_child_keys')
        failed = True
    return 'failed' if failed else 'proven'


def _arg_check(call, payload, exits):
    """C8：实参逐个槽位核对；源码侧判不了的实参如实记 unjudged。"""
    args = payload.get('args') or []
    if len(args) != len(call['args']):
        exits.append('C8_argc_mismatch')
        return 'failed', 0
    unjudged = 0
    failed = False
    for slot, (source, record) in enumerate(zip(call['args'], args)):
        if record.get('slot') != slot:
            exits.append('C8_arg_slot_mismatch')
            failed = True
        if record.get('ptr') != f"{call['ptr']}/args/{slot}":
            exits.append('C8_arg_ptr_mismatch')
            failed = True
        if source['value_kind'] is None:
            unjudged += 1
            continue
        if record.get('value_kind') != source['value_kind']:
            exits.append('C8_arg_kind_mismatch')
            failed = True
            continue
        if source['value_kind'] == 'lit' and not _num_eq(
                record.get('literal'), source['literal']):
            exits.append('C8_arg_literal_mismatch')
            failed = True
    return ('failed' if failed else 'proven'), unjudged


def _dep_check(call, row, records, endpoints, exits):
    """C8：合同终点 → 唯一 O-DEP 记录，目标与实参逐项核对。"""
    primitive = endpoints.get(call['method'])
    if primitive is None:
        return 'unjudged', 'endpoint_outside_contract', 0
    owed = 'O-DEP' in (row.get('obligations') or [])
    deps = [rec for rec in records
            if rec.get('obligation') == 'O-DEP'
            and (rec.get('evidence') or {}).get('source_ptr') == call['ptr']]
    if not owed:
        if deps:
            exits.append('C8_dep_not_owed')
            return 'failed', None, 0
        return 'unjudged', 'ledger_obligation_absent', 0
    if not deps:
        exits.append('C8_dep_absent')
        return 'failed', None, 0
    if len(deps) > 1:
        exits.append('C8_dep_multiple')
        return 'failed', None, 0
    reps = deps[0].get('representations') or []
    payload = (reps[0] if reps else {}).get('payload') or {}
    if (payload.get('target') or {}).get('primitive_id') != primitive:
        exits.append('C8_endpoint_mismatch')
        return 'failed', None, 0
    status, unjudged = _arg_check(call, payload, exits)
    return status, None, unjudged


def check_content(call, row, records, endpoints, sha, exits):
    """→ (content 状态, 原因, 未判实参数)。"""
    struct_status = _struct_record(call, row, records, sha, exits)
    dep_status, reason, unjudged = _dep_check(
        call, row, records, endpoints, exits)
    if 'failed' in (struct_status, dep_status):
        return 'failed', None, unjudged
    if dep_status == 'unjudged':
        return 'unjudged', reason, unjudged
    return 'proven', None, unjudged
