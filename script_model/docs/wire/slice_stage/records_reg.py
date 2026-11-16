# -*- coding: utf-8 -*-
"""records_reg — 注册/触发/动作三类记录的内容对账。

三类记录说的是不同的事：

- **O-REG（注册）**：某个效果由哪些装配记录组成、创建点在哪、注册语句在哪。可核对：
  `assembly` 里每个记录 id 都指向本源文件里真实存在的 `O-DECL-ATTR` 记录、这些记录的
  `effect_binding` 都指向同一个创建点，且 `creation.call_ptr` 在该源码里确实是一次
  `Effect.CreateEffect` / `Clone` 调用。
- **O-TRIGGER（触发码）**：某条装配语句把效果码设成什么、该效果是什么类型。可核对：
  该语句在源码里是 `SetCode(<码>)`，码的文本等于记录写的常量名；同一条效果上的
  `SetType(...)` 实参里含记录声称的效果类型。
- **O-ACTION（动作原语）**：某条语句调用了哪个动作原语、实参是什么。可核对：终点名映射
  自合同登记表，实参文本与记录一致（数字按值比）。
"""
from . import records_attr, records_content, records_repr

CREATE_ENDPOINTS = ('Effect.CreateEffect', 'CreateEffect', 'Clone')


def _payload(record):
    return (record.get('representations') or [{}])[0].get('payload') or {}


def _call_text(node):
    return (node or {}).get('text') or ''


def check_registration(path, record, index, records_by_id):
    payload = _payload(record)
    row = {'path': path, 'id': record.get('id'), 'obligation': 'O-REG'}
    assembly = payload.get('assembly') or []
    if not assembly:
        row['status'] = 'assembly_empty'
        return row
    missing = [key for key in assembly if key not in records_by_id]
    row['assembly_size'] = len(assembly)
    row['assembly_missing'] = missing[:5]
    if missing:
        row['status'] = 'assembly_record_missing'
        return row
    bindings = set()
    not_decl = []
    for key in assembly:
        entry = records_by_id[key]
        if entry.get('obligation') != 'O-DECL-ATTR':
            not_decl.append(key)
            continue
        bindings.add(_payload(entry).get('effect_binding'))
    row['assembly_bindings'] = len(bindings)
    row['assembly_not_decl_attr'] = not_decl[:5]
    if not_decl:
        row['status'] = 'assembly_not_decl_attr'
        return row
    if len(bindings) > 1:
        row['status'] = 'assembly_cross_effect'
        return row
    creation = (payload.get('creation') or {}).get('call_ptr')
    row['creation_call_ptr'] = creation
    if creation:
        node, reason = records_content._locate(creation, index)
        if node is None:
            row['status'] = reason or 'creation_ptr_unresolved'
            return row
        text = _call_text(node)
        row['creation_text'] = text
        if not any(endpoint in text for endpoint in CREATE_ENDPOINTS):
            row['status'] = 'creation_not_effect_creation'
            return row
    row['status'] = 'agrees'
    return row


def check_trigger(path, record, index):
    payload = _payload(record)
    ptr = (record.get('evidence') or {}).get('source_ptr') or ''
    row = {'path': path, 'id': record.get('id'), 'obligation': 'O-TRIGGER',
           'ptr': ptr}
    node, reason = records_content._locate(ptr, index)
    if node is None:
        row['status'] = reason
        return row
    calls = records_content.calls_in(node)
    set_code = [call for call in calls if call['endpoint'].endswith('SetCode')]
    row['source_endpoints'] = [call['endpoint'] for call in calls]
    if not set_code:
        row['status'] = 'code_call_missing'
        return row
    claimed = payload.get('code')
    actual = set_code[0]['args'][0] if set_code[0]['args'] else None
    row['claimed_code'] = claimed
    row['source_code'] = actual
    if claimed is not None and actual is not None and \
            records_attr._same_literal(actual, claimed) is False:
        row['status'] = 'code_differs'
        return row
    claimed_type = payload.get('effect_type')
    row['claimed_effect_type'] = claimed_type
    if claimed_type:
        types = [call for call in calls
                 if call['endpoint'].endswith('SetType')]
        if not types:
            # 同一效果的 SetType 可能在前面的语句里：本片不猜，如实记未判
            row['status'] = 'effect_type_unchecked'
            return row
        row['source_types'] = types[0]['args']
        if not any(claimed_type in arg for arg in types[0]['args']):
            row['status'] = 'effect_type_differs'
            return row
    row['status'] = 'agrees'
    return row


def check_action(path, record, index, names):
    payload = _payload(record)
    ptr = (record.get('evidence') or {}).get('source_ptr') or ''
    row = {'path': path, 'id': record.get('id'), 'obligation': 'O-ACTION',
           'ptr': ptr}
    node, reason = records_content._locate(ptr, index)
    if node is None:
        row['status'] = reason
        return row
    calls = records_content.calls_in(node)
    expected = names.get(payload.get('primitive_id'))
    row['expected_endpoint'] = expected
    row['source_endpoints'] = [call['endpoint'] for call in calls]
    if not expected:
        row['status'] = 'no_expected_endpoint'
        return row
    matching = [call for call in calls
                if records_content._bare(call['endpoint'])
                == records_content._bare(expected)]
    if not matching:
        row['status'] = 'endpoint_differs'
        return row
    call = matching[0]
    mismatched = []
    compared = 0
    for arg in payload.get('args') or []:
        slot = arg.get('slot')
        literal = arg.get('literal')
        if literal is None or not isinstance(slot, int) or \
                not 0 <= slot < len(call['args']):
            continue
        actual = call['args'][slot]
        compared += 1
        if not records_attr._same_literal(actual, literal):
            mismatched.append({'slot': slot, 'claimed': literal,
                               'source': actual})
    row['args_compared'] = compared
    row['args_mismatched'] = mismatched
    row['status'] = 'args_differ' if mismatched else 'agrees'
    return row


def summarize(rows):
    statuses = {}
    by_obligation = {}
    for row in rows:
        statuses[row['status']] = statuses.get(row['status'], 0) + 1
        bucket = by_obligation.setdefault(row['obligation'], {})
        bucket[row['status']] = bucket.get(row['status'], 0) + 1
    return {'records': len(rows), 'statuses': dict(sorted(statuses.items())),
            'by_obligation': {key: dict(sorted(value.items()))
                              for key, value in sorted(by_obligation.items())},
            'agrees': statuses.get('agrees', 0)}
