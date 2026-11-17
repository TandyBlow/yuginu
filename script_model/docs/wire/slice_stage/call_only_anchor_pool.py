# -*- coding: utf-8 -*-
"""call_only_anchor_pool — C3' 的池级扩展（只读）。

对每个脚本的顶层具名函数：若函数体每条语句都是 `call_stmt`，要求账本在
`/functions/<fn>/body/body/<i>/expr`（i=0..n-1）恰各有一行 `Call`/`Invoke`，
且没有其他语句根的调用行（嵌套子指针不计）。语句根集合相等 ⇒ 下标由穷举锚定。
不判调用内容；同名/嵌套冲突函数跳过并计数。
"""
import argparse
import collections
import json
import pathlib
import re
import zipfile

from second_impl import lua_parse_stmt

FUNC_KINDS = ('function_def', 'local_function')
ROOTS = re.compile(r'^/functions/(.+)/body/body/(\d+)/expr$')


def _nested_names(node, out):
    if isinstance(node, list):
        for item in node:
            _nested_names(item, out)
        return
    if not isinstance(node, dict):
        return
    if node.get('kind') in FUNC_KINDS and node.get('name'):
        out.add(node['name'])
    elif node.get('kind') == 'function' and node.get('name'):
        out.add(node['name'])
    for key, value in node.items():
        if key != 'text':
            _nested_names(value, out)


def functions_of(src):
    body = lua_parse_stmt.parse(src)
    tops = [stmt for stmt in body if stmt.get('kind') in FUNC_KINDS]
    counts = collections.Counter(stmt.get('name') for stmt in tops)
    nested = set()
    for stmt in body:
        if stmt.get('kind') not in FUNC_KINDS:
            _nested_names(stmt, nested)
    out, skipped = {}, collections.Counter()
    for stmt in tops:
        name = stmt.get('name')
        if counts[name] > 1:
            skipped['duplicate'] += 1
            continue
        if name in nested:
            skipped['nested_collision'] += 1
            continue
        out[name] = stmt.get('body') or []
    return out, skipped


def run(zip_path, ledger_path, out_dir):
    archive = zipfile.ZipFile(zip_path)
    totals = collections.Counter()
    samples = []
    state = {'path': None, 'rows': []}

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
        totals['scripts'] += 1
        functions, skipped = functions_of(src)
        totals['skipped_duplicate'] += skipped['duplicate']
        totals['skipped_nested_collision'] += skipped['nested_collision']
        for function, body in functions.items():
            if not body or any(stmt.get('kind') != 'call_stmt'
                               for stmt in body):
                continue
            totals['call_only_functions'] += 1
            totals['statements'] += len(body)
            prefix = f'/functions/{function}/body/body/'
            expected = {f'{prefix}{slot}/expr' for slot in range(len(body))}
            actual = set()
            for row in rows:
                if row.get('node_kind') not in ('Call', 'Invoke'):
                    continue
                ptr = row.get('ptr') or ''
                match = ROOTS.match(ptr)
                if not match or match.group(1) != function:
                    continue
                if match.group(2).isdigit() and \
                        ptr.endswith('/expr'):
                    actual.add(ptr)
            if actual == expected:
                totals['anchored_functions'] += 1
                continue
            totals['mismatch_functions'] += 1
            missing = sorted(expected - actual)
            extra = sorted(actual - expected)
            if missing:
                totals['missing_roots'] += len(missing)
            if extra:
                totals['extra_roots'] += len(extra)
            if len(samples) < 30:
                samples.append({'path': path, 'function': function,
                                'missing': missing[:3], 'extra': extra[:3]})

    with open(ledger_path, encoding='utf-8') as stream:
        for line in stream:
            row = json.loads(line)
            if row.get('path') != state['path']:
                flush()
                state['path'] = row.get('path')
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
    parser = argparse.ArgumentParser(description='C3\' 池级调用-only 锚点')
    parser.add_argument('--zip', default='D:/software/MDPro3/Data/script.zip')
    parser.add_argument('--ledger',
                        default='script_model/_out/completeness_final/'
                                'node_ledger.jsonl')
    parser.add_argument('--out', required=True)
    args = parser.parse_args(argv)
    summary = run(args.zip, args.ledger, args.out)
    print(json.dumps(summary['totals'], ensure_ascii=False, sort_keys=True))


if __name__ == '__main__':
    main()
