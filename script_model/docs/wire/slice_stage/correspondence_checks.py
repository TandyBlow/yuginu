# -*- coding: utf-8 -*-
"""correspondence_checks — 切片 S 的对应判据（C1–C5）与判定合成。

判据只回答两件事，**分开登记**：
- `correspondence`：源码这次调用 ↔ 账本这一行，是不是同一次出现；
- `content`：这一行/这条记录的内容是否与源码一致（见 `correspondence_content`）。
`correspondence=proven` 不表示内容正确；`content=proven` 不表示未受检字段正确。
"""
from . import correspondence_content, correspondence_source


def _row_index(rows):
    index, multiple = {}, set()
    for row in rows:
        ptr = row.get('ptr')
        if ptr in index:
            multiple.add(ptr)
        index[ptr] = row
    return index, multiple


def _check_anchor(anchor, index, exits):
    row = index.get(anchor['ptr'])
    if row is None:
        exits.append('C3_anchor_absent')
        return False
    if row.get('node_kind') != anchor['node_kind']:
        exits.append('C3_anchor_kind_mismatch')
        return False
    return True


def _check_position(call, row, multiple, exits):
    """C4：独立算出的位置上有且仅有这一行，且五个可核对字段一致。"""
    if multiple and call['ptr'] in multiple:
        exits.append('C4_row_multiple')
        return 'unproven'
    if row is None:
        exits.append('C4_row_absent')
        return 'unproven'
    callee = row.get('callee') or {}
    bad = False
    if row.get('function') != call['function']:
        exits.append('C4_function_field_mismatch')
        bad = True
    if row.get('node_kind') != 'Invoke':
        exits.append('C4_kind_mismatch')
        bad = True
    if callee.get('method') != call['method']:
        exits.append('C4_method_mismatch')
        bad = True
    if callee.get('receiver_lexical') != call['receiver']:
        exits.append('C4_receiver_mismatch')
        bad = True
    if row.get('span') != call['line']:
        exits.append('C4_span_mismatch')
        bad = True
    return 'disproven' if bad else 'proven'


def _enumeration_anchors(slice_result, index):
    """C3'：函数体全为 call_stmt 时，用 Invoke 行集合恰好覆盖全部语句下标来锚定。"""
    blocks = {block['name']: block for block in slice_result['blocks']
              if block['in_scope']}
    ok, failed = set(), set()
    for function, block in blocks.items():
        body = block.get('body') or []
        if not body or any(stmt.get('kind') != 'call_stmt' for stmt in body):
            continue
        prefix = f'/functions/{function}/body/body/'
        expected = {f'{prefix}{slot}/expr' for slot in range(len(body))}
        actual = set()
        for ptr, row in index.items():
            if row.get('node_kind') != 'Invoke' or not ptr.startswith(prefix):
                continue
            rest = ptr[len(prefix):]
            if rest.endswith('/expr') and rest[:-len('/expr')].isdigit():
                actual.add(ptr)
        (ok if actual == expected else failed).add(function)
    return ok, failed


def check_calls(slice_result, rows, records, endpoints, sha):
    """逐调用判定。返回 (call 结果列表, 锚点统计)。"""
    index, multiple = _row_index(rows)
    sha_ok = all(row.get('source_sha256') == sha for row in rows)
    anchor_ok, anchor_fail = 0, {}
    for anchor in slice_result['anchors']:
        exits = []
        if _check_anchor(anchor, index, exits):
            anchor_ok += 1
        else:
            anchor_fail.setdefault(anchor['function'], []).append(
                {'ptr': anchor['ptr'], 'exits': exits})
    anchored = {anchor['function'] for anchor in slice_result['anchors']}
    enumerated, enum_failed = _enumeration_anchors(slice_result, index)
    swaps = correspondence_source.swap_ambiguous(slice_result['calls'])
    results = []
    for call in slice_result['calls']:
        exits = []
        if not sha_ok:
            exits.append('C1_row_sha_mismatch')
        if call['function'] in anchor_fail:
            exits.append('C3_index_not_anchored')
        if call['function'] in enum_failed:
            exits.append('C3_enumeration_mismatch')
        status = _check_position(call, index.get(call['ptr']), multiple, exits)
        if not sha_ok and status == 'proven':
            status = 'unproven'
        if call['ptr'] in swaps:
            exits.append('C5_swap_ambiguous')
            if status == 'proven':
                status = 'unproven'
        content, reason, unjudged = 'unjudged', 'correspondence_not_proven', 0
        if status == 'proven':
            content, reason, unjudged = correspondence_content.check_content(
                call, index[call['ptr']], records, endpoints, sha, exits)
        elif status == 'disproven':
            reason = 'correspondence_disproven'
        results.append({
            'ptr': call['ptr'], 'function': call['function'],
            'index': call['index'], 'line': call['line'],
            'method': call['method'], 'receiver': call['receiver'],
            'correspondence': status, 'content': content,
            'content_reason': reason, 'unjudged_args': unjudged,
            'index_anchored': call['function'] in anchored
            or call['function'] in enumerated,
            'index_anchor': ('statement' if call['function'] in anchored
                             else 'enumeration' if call['function'] in
                             enumerated else None),
            'exits': exits})
    return results, {'needed': len(slice_result['anchors']), 'ok': anchor_ok,
                     'enumeration': len(enumerated),
                     'enumeration_failed': sorted(enum_failed),
                     'failures': anchor_fail}
