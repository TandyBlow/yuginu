# -*- coding: utf-8 -*-
"""correspondence_reverse — 反向覆盖（C9）：账本里每条 Invoke 行都要有源码出处。

只扫 `/functions/<f>/body/body/<i>/expr` 形态的 `Invoke` 行。没有对应源码调用的行按
原因分开登记；**不把"源码没有"直接写成"账本错"**，因为生产可能索引了本片不覆盖的
声明形式或嵌套函数。
"""


def _shape(ptr):
    parts = (ptr or '').lstrip('/').split('/')
    if len(parts) == 6 and parts[0] == 'functions' and parts[2] == 'body' \
            and parts[3] == 'body' and parts[4].isdigit() and parts[5] == 'expr':
        return parts[1], int(parts[4])
    return None


def check_reverse(slice_result, rows, call_ptrs):
    """→ {matched, out_of_scope, unattributed}；unattributed 才是 C9 失败。"""
    blocks = {block['name']: block for block in slice_result['blocks']}
    nested = slice_result['nested_names']
    matched, out_of_scope, unattributed = 0, {}, []
    for row in rows:
        if row.get('node_kind') != 'Invoke':
            continue
        shape = _shape(row.get('ptr'))
        if shape is None:
            continue
        name, index = shape
        if row.get('ptr') in call_ptrs:
            matched += 1
            continue
        block = blocks.get(name)
        if block is None:
            reason = ('out_of_scope_nested_function' if name in nested
                      else 'C9_function_without_source')
        elif not block['in_scope']:
            reason = 'out_of_scope_function'
        elif index >= len(block['body']):
            reason = 'C9_index_out_of_range'
        else:
            stmt = block['body'][index]
            if stmt.get('kind') != 'call_stmt':
                reason = 'C9_row_without_source'
            elif (stmt.get('expr') or {}).get('kind') != 'invoke' or \
                    ((stmt['expr'].get('obj') or {}).get('kind') != 'name'):
                reason = 'out_of_scope_shape'
            else:
                reason = 'C9_unmatched_in_scope_call'
        if reason.startswith('C9_'):
            unattributed.append({
                'ptr': row['ptr'], 'node_kind': row.get('node_kind'),
                'method': (row.get('callee') or {}).get('method'),
                'exits': [reason]})
        else:
            out_of_scope[reason] = out_of_scope.get(reason, 0) + 1
    return {'matched': matched, 'out_of_scope': dict(sorted(out_of_scope.items())),
            'unattributed': unattributed}


def check_records(rows, records):
    """交付记录 → 账本实例（C11）：不得凭空增加，不得改指针/义务。

    只查 `records → ledger`（伪造/错配），不查 `ledger → records`（未认领缺口
    由缺口账登记，不在此判为失败）。
    """
    by_id, duplicate = {}, set()
    for row in rows:
        for inst in row.get('translation') or []:
            iid = inst.get('id')
            if iid in by_id:
                duplicate.add(iid)
            by_id[iid] = (row.get('ptr'), inst.get('obligation'))
    matched, unmatched, mismatched, seen = 0, [], [], set()
    for rec in records:
        iid = rec.get('id')
        if iid not in by_id:
            unmatched.append({'id': iid, 'exits': ['C11_record_without_row']})
            continue
        if iid in seen:
            mismatched.append({'id': iid, 'exits': ['C11_record_multiple']})
            continue
        seen.add(iid)
        ptr, obligation = by_id[iid]
        exits = []
        if (rec.get('evidence') or {}).get('source_ptr') != ptr:
            exits.append('C11_record_ptr_mismatch')
        if rec.get('obligation') != obligation:
            exits.append('C11_record_obligation_mismatch')
        if exits:
            mismatched.append({'id': iid, 'exits': exits})
        else:
            matched += 1
    return {'records': len(records), 'matched': matched,
            'unmatched': unmatched, 'mismatched': mismatched,
            'ledger_duplicate_ids': sorted(duplicate)}
