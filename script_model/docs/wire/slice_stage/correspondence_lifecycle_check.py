# -*- coding: utf-8 -*-
"""correspondence_lifecycle_check — O-REG 生命周期逐记录判据。"""

from . import correspondence_binding as binding
from .correspondence_decl_check import _rhs_kind


def _registration(call, reg, totals):
    if call is None:
        totals['C15_registration_absent'] += 1
        return False
    ok = ((call['shape'] == 'invoke' and call['method'] == 'RegisterEffect')
          or (call['shape'] == 'field_call'
              and call.get('receiver') == 'Duel'
              and call['method'] == 'RegisterEffect'))
    if not ok:
        totals['C15_registration_shape'] += 1
        return False
    if reg.get('arg_ptr') != call['ptr'] + '/args/0':
        totals['C15_arg_ptr'] += 1
        return False
    return True


def _creation(call, payload, defs, by_ptr, totals):
    creation = payload.get('creation') or {}
    owner = call['args_texts'][0] if call.get('args_texts') else ''
    if payload.get('runtime_context', {}).get('owner') != owner:
        totals['C15_owner'] += 1
        return False
    item, reason = binding.unique_binding(
        defs, call['function'], owner, call['ptr'])
    if item is None:
        totals['binding_' + reason] += 1
        return None
    if item['value_ptr'] != creation.get('call_ptr'):
        totals['C15_creation_mismatch'] += 1
        return False
    if _rhs_kind(item['value_ptr'], by_ptr) is None:
        totals['creation_rhs_unsupported'] += 1
        return None
    used = [cand.get('ptr') for cand in creation.get('source_candidates') or []
            if cand.get('verdict') == 'used']
    if creation.get('call_ptr') not in used:
        totals['C15_source_candidates'] += 1
        return False
    return True


def _assembly(call, payload, owner, path, by_ptr, totals):
    listed = set()
    for key in payload.get('assembly') or []:
        parts = str(key).split('#')
        if len(parts) < 3 or parts[0] != path:
            totals['C15_assembly_key'] += 1
            continue
        ptr = parts[1]
        listed.add(ptr)
        node = by_ptr.get(ptr)
        if node is None or node.get('function') != call['function'] \
                or node.get('receiver') != owner \
                or not (node.get('method') or '').startswith('Set'):
            totals['C15_assembly_key'] += 1
    totals['assembly_keys'] += len(listed)
    unlisted = 0
    for node in by_ptr.values():
        if node.get('function') == call['function'] \
                and node.get('receiver') == owner \
                and (node.get('method') or '').startswith('Set') \
                and node['ptr'] not in listed:
            unlisted += 1
    totals['assembly_unlisted_calls'] += unlisted


def _check(record, call, path, defs, by_ptr, sha, totals):
    reps = record.get('representations') or []
    if len(reps) != 1 or reps[0].get('kind') != 'lifecycle_record':
        totals['C15_representation'] += 1
        return
    if (record.get('evidence') or {}).get('source_sha256') != sha:
        totals['C15_sha_mismatch'] += 1
        return
    payload = reps[0].get('payload') or {}
    reg = payload.get('registration') or {}
    if not _registration(call, reg, totals):
        return
    totals['registration_ok'] += 1
    state = _creation(call, payload, defs, by_ptr, totals)
    if state is False:
        return
    if state is None:
        totals['content_unjudged'] += 1
        return
    owner = call['args_texts'][0]
    before = totals['C15_assembly_key']
    _assembly(call, payload, owner, path, by_ptr, totals)
    if totals['C15_assembly_key'] > before:
        totals['content_failed'] += 1
    else:
        totals['content_proven'] += 1
