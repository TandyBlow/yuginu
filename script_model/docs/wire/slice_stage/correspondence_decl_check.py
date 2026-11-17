# -*- coding: utf-8 -*-
"""correspondence_decl_check — O-DECL-ATTR 逐记录判据（实参与绑定）。"""

from . import correspondence_binding as binding


def _arg_check(call, arg, struct_key, totals):
    """→ 'proven' / 'unjudged' / 'failed'。"""
    if not call.get('args'):
        totals['decl_no_source_arg'] += 1
        return 'unjudged'
    source = call['args'][0]
    if source['value_kind'] is None:
        totals['arg_unjudged'] += 1
        return 'unjudged'
    if arg.get('value_kind') != source['value_kind']:
        totals['C9_arg_kind_mismatch'] += 1
        return 'failed'
    if source['value_kind'] == 'lit':
        if arg.get('literal') != source['literal']:
            totals['C9_arg_literal_mismatch'] += 1
            return 'failed'
        totals['arg_proven'] += 1
        return 'proven'
    if source['value_kind'] == 'const_ref':
        if arg.get('const_ref') != source['literal']:
            totals['C9_arg_const_mismatch'] += 1
            return 'failed'
    elif source['value_kind'] == 'name':
        if arg.get('name') != source['literal']:
            totals['C9_arg_name_mismatch'] += 1
            return 'failed'
    parent = arg.get('parent_struct')
    if not isinstance(parent, dict):
        totals['C9_parent_missing'] += 1
        return 'failed'
    if parent.get('slot_ptr') != call['ptr'] + '/args/0':
        totals['C9_parent_slot_mismatch'] += 1
        return 'failed'
    if parent.get('key') != struct_key:
        totals['C9_parent_key_mismatch'] += 1
        return 'failed'
    totals['arg_proven'] += 1
    return 'proven'


def _rhs_kind(value_ptr, by_ptr):
    node = by_ptr.get(value_ptr)
    if node is None:
        return None
    if node['shape'] == 'field_call' and node.get('receiver') == 'Effect' \
            and node.get('method') == 'CreateEffect':
        return 'create'
    if node['shape'] == 'invoke' and node.get('method') == 'Clone':
        return 'clone'
    return None


def _binding_check(call, payload, defs, by_ptr, totals):
    claimed = payload.get('effect_binding')
    if claimed is None:
        totals['binding_null'] += 1
        return 'unjudged'
    item, reason = binding.unique_binding(defs, call['function'],
                                          call.get('receiver'), call['ptr'])
    if item is None:
        totals['binding_' + reason] += 1
        return 'unjudged'
    kind = _rhs_kind(item['value_ptr'], by_ptr)
    if kind is None:
        totals['binding_unsupported'] += 1
        return 'unjudged'
    if claimed != item['value_ptr']:
        totals['C10_binding_mismatch'] += 1
        return 'failed'
    totals['binding_proven'] += 1
    return 'proven'


def _check_record(record, row, call, defs, by_ptr, sha, totals):
    reps = record.get('representations') or []
    if len(reps) != 1 or reps[0].get('kind') != 'decl_slot':
        totals['C9_representation'] += 1
        return
    evidence = record.get('evidence') or {}
    if evidence.get('source_ptr') != call['ptr']:
        totals['C9_ptr_mismatch'] += 1
    if evidence.get('source_sha256') != sha:
        totals['C9_sha_mismatch'] += 1
        return
    entries = [item for item in row.get('translation') or []
               if item.get('obligation') == 'O-REPR-STRUCT']
    if len(entries) != 1:
        totals['C9_struct_key_absent'] += 1
        return
    payload = reps[0].get('payload') or {}
    arg_state = _arg_check(call, payload.get('arg') or {},
                           entries[0].get('id'), totals)
    if arg_state == 'failed':
        totals['arg_failed'] += 1
    state = _binding_check(call, payload, defs, by_ptr, totals)
    if arg_state == 'failed' or state == 'failed':
        totals['content_failed'] += 1
    elif arg_state == 'proven' and state == 'proven':
        totals['content_proven'] += 1
    else:
        totals['content_unjudged'] += 1
