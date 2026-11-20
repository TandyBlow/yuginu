# -*- coding: utf-8 -*-
"""function_anchor_pool — 每个顶层函数的语句下标锚定覆盖（只读）。

对每个函数：
- 语句锚点：非调用语句在 `/body/body/<i>` 恰有一行且 kind 相符（C3 的池级形式）；
- 枚举锚点：全调用函数语句根集合相等（C3'）；
- 两者皆无且函数含调用 ⇒ `unanchored`。
不判调用内容；同名/嵌套冲突、未建模语句种类分别计数。
"""
import argparse
import collections
import json
import pathlib
import re
import zipfile

from .call_only_anchor_pool import FUNC_KINDS, functions_of

ANCHOR = {'local': 'LocalAssign', 'assign': 'Assign', 'return': 'ReturnStep',
          'if': 'IfStep', 'while': 'WhileStep', 'repeat': 'RepeatStep',
          'for_num': 'ForNumStep', 'for_in': 'ForInStep',
          'goto': 'GotoStep', 'label': 'LabelStep'}


def _check(body, rows, function):
    """→ (anchor_count, enum_ok, unknown_kinds)。rows: ptr → node_kind。"""
    anchors, unknown = 0, set()
    for index, stmt in enumerate(body):
        kind = stmt.get('kind')
        if kind == 'call_stmt':
            continue
        want = ANCHOR.get(kind)
        if want is None:
            unknown.add(kind)
            continue
        row = rows.get(f'/functions/{function}/body/body/{index}')
        if row == want:
            anchors += 1
    enum_ok = False
    if body and all(stmt.get('kind') == 'call_stmt' for stmt in body):
        prefix = f'/functions/{function}/body/body/'
        expected = {f'{prefix}{slot}/expr' for slot in range(len(body))}
        actual = {ptr for ptr, kind in rows.items()
                  if kind in ('Call', 'Invoke') and
                  re.fullmatch(re.escape(prefix) + r'\d+/expr', ptr)}
        enum_ok = actual == expected
    return anchors, enum_ok, unknown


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
        functions, skipped = functions_of(src)
        totals['skipped_duplicate'] += skipped['duplicate']
        totals['skipped_nested_collision'] += skipped['nested_collision']
        by_fn = collections.defaultdict(dict)
        for row in rows:
            by_fn[row.get('function')][row.get('ptr')] = row.get('node_kind')
        for function, body in functions.items():
            if not body:
                continue
            totals['functions'] += 1
            if any(stmt.get('kind') == 'call_stmt' for stmt in body):
                totals['functions_with_calls'] += 1
            anchors, enum_ok, unknown = _check(body, by_fn[function], function)
            if unknown:
                totals['functions_with_unknown_kind'] += 1
            if anchors and enum_ok:
                totals['anchored_both'] += 1
            elif anchors:
                totals['anchored_statement'] += 1
            elif enum_ok:
                totals['anchored_enum'] += 1
            else:
                totals['unanchored'] += 1
                if len(samples) < 30:
                    samples.append({'path': path, 'function': function,
                                    'kinds': [stmt.get('kind') for stmt in body][:8],
                                    'unknown': sorted(unknown)})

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
    parser = argparse.ArgumentParser(description='顶层函数下标锚定覆盖')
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
