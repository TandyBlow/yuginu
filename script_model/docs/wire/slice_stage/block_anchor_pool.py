# -*- coding: utf-8 -*-
"""block_anchor_pool — 每个语句块的下标锚定覆盖（只读）。

递归覆盖函数体、if 分支/orelse、while/repeat/for/do 体、local function 体：
- 语句锚：非调用语句在 `<block>/body/<i>` 恰有一行且 kind 相符；
- 枚举锚：块内全为 call_stmt 且语句根集合与账本调用行集合相等；
- 两者皆无 ⇒ unanchored。表达式内函数字面量体不在本片（另由节点对应覆盖）。
"""
import argparse
import collections
import json
import pathlib
import re
import zipfile

from .call_only_anchor_pool import functions_of

ANCHOR = {'local': 'LocalAssign', 'assign': 'Assign', 'return': 'ReturnStep',
          'if': 'IfStep', 'while': 'WhileStep', 'repeat': 'RepeatStep',
          'for_num': 'ForNumStep', 'for_in': 'ForInStep',
          'goto': 'GotoStep', 'label': 'LabelStep',
          'local_function': 'LocalFuncDef'}


def prefix_ok(statements, first_unknown, full, rows):
    """未建模语句之前的前缀：每个语句根行存在且 kind 相符 ⇒ 前缀内调用下标被钉住。"""
    if first_unknown is None or first_unknown == 0:
        return False
    for index in range(first_unknown):
        stmt = statements[index]
        kind = stmt.get('kind')
        if kind == 'call_stmt':
            expr = stmt.get('expr') or {}
            want = 'Invoke' if expr.get('kind') == 'invoke' else 'Call'
            if rows.get(f'{full}/body/{index}/expr') != want:
                return False
            continue
        want = ANCHOR.get(kind)
        if want is None or rows.get(f'{full}/body/{index}') != want:
            return False
    return any(stmt.get('kind') == 'call_stmt'
               for stmt in statements[:first_unknown])


def blocks_of(body, root):
    out = []

    def walk_expr(node, ptr):
        kind = node.get('kind')
        if kind == 'function':
            walk(f'{ptr}/body', node.get('body') or [])
        elif kind == 'binop':
            walk_expr(node.get('lhs') or {}, f'{ptr}/lhs')
            walk_expr(node.get('rhs') or {}, f'{ptr}/rhs')
        elif kind == 'unop':
            walk_expr(node.get('operand') or {}, f'{ptr}/operand')
        elif kind == 'paren':
            walk_expr(node.get('inner') or {}, f'{ptr}/expr')
        elif kind == 'table':
            for slot, entry in enumerate(node.get('fields') or []):
                base = f'{ptr}/entries/{slot}'
                if entry.get('kind') == 'item':
                    walk_expr(entry.get('value') or {}, f'{base}/value')
                elif entry.get('kind') == 'index_field':
                    walk_expr(entry.get('key') or {}, f'{base}/key')
                    walk_expr(entry.get('value') or {}, f'{base}/value')
        elif kind == 'field':
            walk_expr(node.get('obj') or {}, f'{ptr}/obj')
        elif kind == 'index':
            walk_expr(node.get('obj') or {}, f'{ptr}/obj')
            walk_expr(node.get('key') or {}, f'{ptr}/key')
        elif kind == 'invoke':
            walk_expr(node.get('obj') or {}, f'{ptr}/obj')
            for slot, arg in enumerate(node.get('args') or []):
                walk_expr(arg, f'{ptr}/args/{slot}')
        elif kind == 'call':
            walk_expr(node.get('callee') or {}, f'{ptr}/callee')
            for slot, arg in enumerate(node.get('args') or []):
                walk_expr(arg, f'{ptr}/args/{slot}')

    def walk_stmt_exprs(stmt, ptr):
        kind = stmt.get('kind')
        if kind in ('local', 'assign'):
            for slot, value in enumerate(stmt.get('values') or []):
                walk_expr(value, f'{ptr}/values/{slot}')
            for slot, target in enumerate(stmt.get('targets') or []):
                walk_expr(target, f'{ptr}/targets/{slot}')
        elif kind == 'call_stmt':
            walk_expr(stmt.get('expr') or {}, f'{ptr}/expr')
        elif kind == 'return':
            for slot, value in enumerate(stmt.get('exprs') or []):
                walk_expr(value, f'{ptr}/values/{slot}')
        elif kind == 'if':
            for slot, branch in enumerate(stmt.get('branches') or []):
                walk_expr(branch.get('cond') or {},
                          f'{ptr}/branches/{slot}/cond')
        elif kind == 'while':
            walk_expr(stmt.get('cond') or {}, f'{ptr}/cond')
        elif kind == 'repeat':
            walk_expr(stmt.get('cond') or {}, f'{ptr}/cond')
        elif kind == 'for_num':
            for name, slot in (('start', 0), ('stop', 1), ('step', 2)):
                exprs = stmt.get('exprs') or []
                if slot < len(exprs):
                    walk_expr(exprs[slot], f'{ptr}/{name}')
        elif kind == 'for_in':
            for slot, value in enumerate(stmt.get('exprs') or []):
                walk_expr(value, f'{ptr}/iter_exprs/{slot}')

    def walk(prefix, statements):
        out.append((prefix, statements))
        for index, stmt in enumerate(statements):
            ptr = f'{prefix}/body/{index}'
            kind = stmt.get('kind')
            if kind == 'if':
                for slot, branch in enumerate(stmt.get('branches') or []):
                    walk(f'{ptr}/branches/{slot}/body',
                         branch.get('body') or [])
                if stmt.get('orelse') is not None:
                    walk(f'{ptr}/orelse', stmt['orelse'])
            elif kind in ('while', 'repeat', 'for_num', 'for_in', 'do'):
                walk(f'{ptr}/body', stmt.get('body') or [])
            elif kind == 'local_function':
                walk(f'{ptr}/func/body', stmt.get('body') or [])
            walk_stmt_exprs(stmt, ptr)

    walk(root, body)
    return out


def run(zip_path, ledger_path, out_dir, limit=None):
    archive = zipfile.ZipFile(zip_path)
    totals = collections.Counter()
    samples = []
    state = {'path': None, 'rows': []}
    done = 0

    def flush():
        path, rows = state['path'], state['rows']
        state['rows'] = []
        if path is None:
            return
        try:
            src = archive.read(path).decode('utf-8', errors='replace')
        except KeyError:
            totals['missing_source'] += 1
            return
        functions, skipped = functions_of(src)
        totals['skipped_duplicate'] += skipped['duplicate']
        totals['skipped_nested_collision'] += skipped['nested_collision']
        by_fn = collections.defaultdict(dict)
        for row in rows:
            by_fn[row.get('function')][row.get('ptr')] = row.get('node_kind')
        for function, body in functions.items():
            if not body:
                continue
            prefix = f'/functions/{function}/body'
            for full, statements in blocks_of(body, prefix):
                if not statements:
                    continue
                totals['blocks'] += 1
                anchors, unknown = 0, set()
                unknown_indices = []
                for index, stmt in enumerate(statements):
                    kind = stmt.get('kind')
                    if kind == 'call_stmt':
                        continue
                    want = ANCHOR.get(kind)
                    if want is None:
                        unknown.add(kind)
                        unknown_indices.append(index)
                        continue
                    if by_fn[function].get(f'{full}/body/{index}') == want:
                        anchors += 1
                first_unknown = min(unknown_indices) if unknown_indices else None
                prefixed = prefix_ok(statements, first_unknown, full,
                                     by_fn[function])
                has_call = any(stmt.get('kind') == 'call_stmt'
                               for stmt in statements)
                enum_ok = False
                if all(stmt.get('kind') == 'call_stmt'
                       for stmt in statements):
                    expected = {f'{full}/body/{slot}/expr'
                                for slot in range(len(statements))}
                    actual = {ptr for ptr, node in by_fn[function].items()
                              if node in ('Call', 'Invoke') and
                              re.fullmatch(re.escape(full) +
                                           r'/body/\d+/expr', ptr)}
                    enum_ok = actual == expected
                if unknown:
                    totals['blocks_with_unknown_kind'] += 1
                if anchors and enum_ok:
                    totals['anchored_both'] += 1
                elif anchors:
                    totals['anchored_statement'] += 1
                elif enum_ok:
                    totals['anchored_enum'] += 1
                elif prefixed:
                    totals['anchored_prefix'] += 1
                else:
                    totals['unanchored'] += 1
                    totals['unanchored_with_call' if has_call
                           else 'unanchored_no_call'] += 1
                    if len(samples) < 30 and has_call:
                        samples.append({'path': path, 'function': function,
                                        'block': full,
                                        'kinds': [stmt.get('kind') for stmt
                                                  in statements][:8],
                                        'unknown': sorted(unknown)})

    with open(ledger_path, encoding='utf-8') as stream:
        for line in stream:
            row = json.loads(line)
            if row.get('path') != state['path']:
                flush()
                state['path'] = row.get('path')
                done += 1
                if limit is not None and done > limit:
                    break
            state['rows'].append(row)
    flush()
    payload = {'inputs': {'zip': str(zip_path), 'ledger': str(ledger_path)},
               'totals': dict(sorted(totals.items())),
               'samples': samples}
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / 'summary.json').write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')
    return payload


def main(argv=None):
    parser = argparse.ArgumentParser(description='语句块下标锚定覆盖')
    parser.add_argument('--zip', default='D:/software/MDPro3/Data/script.zip')
    parser.add_argument('--ledger',
                        default='script_model/_out/completeness_final/'
                                'node_ledger.jsonl')
    parser.add_argument('--out', required=True)
    parser.add_argument('--limit', type=int, default=None)
    args = parser.parse_args(argv)
    summary = run(args.zip, args.ledger, args.out, args.limit)
    print(json.dumps(summary['totals'], ensure_ascii=False, sort_keys=True))


if __name__ == '__main__':
    main()
