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
