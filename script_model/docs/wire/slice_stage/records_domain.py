# -*- coding: utf-8 -*-
"""records_domain — `domain_call_slot` 的独立对账（Q-CONTRACT-DOMAIN）。

记录说：某个开放实例的指针是一次调用，终点是什么、接收者位置、实参是什么。
核验只读独立 AST：指针必须解析成 invoke/call；终点名逐字相等；实参按
slot 逐个与源码文本做值比较（数字按值、字符串去引号）。
"""
from . import records_attr, records_content


def _endpoint(node):
    if node.get('kind') == 'invoke':
        return node.get('method')
    callee = node.get('callee') or {}
    obj = callee.get('obj') or {}
    if callee.get('kind') == 'field' and obj.get('kind') == 'name':
        return f"{obj.get('name')}.{callee.get('name')}"
    if callee.get('kind') == 'call':
        return '<dynamic>'
    if callee.get('kind') == 'index':
        return '<indexed>'
    return callee.get('name')


def _kind(value):
    kind = str(value or '').lower()
    return 'index' if kind == 'dynindex' else kind


def _receiver(node, ptr):
    if node.get('kind') == 'invoke':
        return node.get('obj'), f'{ptr}/obj'
    callee = node.get('callee') or {}
    if callee.get('kind') == 'field':
        return callee.get('obj'), f'{ptr}/callee'
    return callee, f'{ptr}/callee'


def check_record(path, record, index):
    payload = (record.get('representations') or [{}])[0].get('payload') or {}
    ptr = (record.get('evidence') or {}).get('source_ptr') or ''
    row = {'path': path, 'id': record.get('id'),
           'obligation': record.get('obligation'), 'ptr': ptr}
    call_ptr = payload.get('call_ptr')
    if call_ptr != ptr:
        row['status'] = 'call_ptr_differs'
        return row
    node, reason = records_content._locate(call_ptr, index)
    if not isinstance(node, dict) or node.get('kind') not in ('invoke',
                                                              'call'):
        row['status'] = reason or 'not_a_call'
        return row
    actual_endpoint = _endpoint(node)
    row['expected_endpoint'] = payload.get('endpoint')
    row['source_endpoint'] = actual_endpoint
    if payload.get('endpoint') != actual_endpoint:
        row['status'] = 'endpoint_differs'
        return row
    recv, recv_ptr = _receiver(node, call_ptr)
    claimed = payload.get('receiver') or {}
    row['receiver_ptr'] = recv_ptr
    claimed_kind = _kind(claimed.get('kind'))
    source_kind = _kind((recv or {}).get('kind'))
    if claimed_kind != source_kind:
        row['status'] = 'receiver_kind_differs'
        return row
    calls = records_content.calls_in(node)
    call = calls[0] if calls else {}
    args = call.get('args') or []
    row['args_compared'] = 0
    for arg in payload.get('args') or []:
        slot = arg.get('slot')
        literal = arg.get('literal')
        if not isinstance(slot, int) or not 0 <= slot < len(args):
            row['status'] = 'arg_slot_out_of_range'
            return row
        row['args_compared'] += 1
        if arg.get('value_kind') == 'expr':
            continue
        if literal is None and arg.get('value_kind') == 'lit':
            if str(args[slot]).strip().lower() not in ('nil', 'null'):
                row['status'] = 'args_differ'
                row['arg_slot'] = slot
                return row
            continue
        if records_attr._same_literal(args[slot], literal) is False:
            row['status'] = 'args_differ'
            row['arg_slot'] = slot
            return row
    if len(args) != len(payload.get('args') or []):
        row['status'] = 'arg_count_differs'
        return row
    row['status'] = 'agrees'
    return row
