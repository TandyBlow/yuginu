# -*- coding: utf-8 -*-
"""correspondence_slots_check — O-DURATION / O-LIMIT 逐记录判据。"""


MAPS = {'O-DURATION': 'duration_slot', 'O-LIMIT': 'limit_slot'}


def _duration(call, payload, consts, totals):
    state = 'proven'
    if not call.get('arg_mask_known') or not call['arg_mask_known'][0]:
        totals['mask_unjudged'] += 1
        state = 'unjudged'
    else:
        names = call['arg_plus_names'][0] if call['arg_plus_names'] else []
        subtraction = len(call['arg_names'][0]) != len(names)
        if subtraction:
            # 减法语义未裁定：记录只列减号之后的项，本片不判对错
            totals['mask_with_subtraction'] += 1
            state = 'unjudged'
        elif any(name not in consts for name in names):
            totals['mask_unjudged'] += 1
            state = 'unjudged'
        elif payload.get('mask_members') != names:
            totals['C12_mask_mismatch'] += 1
            state = 'failed'
        else:
            totals['mask_proven'] += 1
    if len(call['args']) > 1:
        source = call['args'][1]
        if source['value_kind'] == 'lit' and isinstance(source['literal'], int):
            if payload.get('count') != source['literal']:
                totals['C12_count_mismatch'] += 1
                return 'failed'
            totals['count_proven'] += 1
            return state
        totals['count_unjudged'] += 1
        return 'unjudged'
    if payload.get('count') is not None:
        totals['C12_count_unexpected'] += 1
        return 'failed'
    totals['count_absent_proven'] += 1
    return state


def _limit(call, payload, totals):
    if not call.get('args'):
        totals['limit_no_arg'] += 1
        return 'unjudged'
    count = call['args'][0]
    state = 'proven'
    if count['value_kind'] == 'lit' and isinstance(count['literal'], int):
        if payload.get('count') != count['literal']:
            totals['C12_limit_count_mismatch'] += 1
            state = 'failed'
        else:
            totals['count_proven'] += 1
    else:
        totals['count_unjudged'] += 1
        state = 'unjudged'
    code = payload.get('code_expr')
    if len(call['args']) < 2:
        if code is not None:
            totals['C12_limit_code_unexpected'] += 1
            return 'failed'
        totals['code_absent_proven'] += 1
        return state
    if not isinstance(code, dict):
        totals['C12_limit_code_missing'] += 1
        return 'failed'
    if code.get('ptr') != call['ptr'] + '/args/1':
        totals['C12_limit_code_ptr'] += 1
        return 'failed'
    source = call['args'][1]
    if source['value_kind'] == 'const_ref':
        if code.get('value_kind') != 'const_ref':
            totals['C12_limit_code_kind'] += 1
            return 'failed'
        if code.get('const_ref') != source['literal']:
            totals['C12_limit_code_value'] += 1
            return 'failed'
    elif code.get('value_kind') != 'expr':
        totals['C12_limit_code_kind'] += 1
        return 'failed'
    totals['code_proven'] += 1
    return state


def _check(record, call, consts, sha, totals):
    reps = record.get('representations') or []
    kind = MAPS.get(record.get('obligation'))
    if len(reps) != 1 or reps[0].get('kind') != kind:
        totals['C12_representation'] += 1
        return
    if (record.get('evidence') or {}).get('source_sha256') != sha:
        totals['C12_sha_mismatch'] += 1
        return
    payload = reps[0].get('payload') or {}
    if record['obligation'] == 'O-DURATION':
        if call['method'] != 'SetReset':
            totals['C12_method_mismatch'] += 1
            return
        state = _duration(call, payload, consts, totals)
    else:
        if call['method'] != 'SetCountLimit':
            totals['C12_method_mismatch'] += 1
            return
        state = _limit(call, payload, totals)
    totals['content_' + state] += 1
