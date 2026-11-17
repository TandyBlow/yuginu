# -*- coding: utf-8 -*-
"""correspondence_pool — 全池 Call/Invoke 行的对应核验（源码映射 ↔ 账本，双向）。

账本按 path 分组流式读；每个脚本独立解析、独立算指针，再与账本同 kind 行双向比较。
产出计数与差异样本，不改任何输入。`--limit` 只用于冒烟，不是抽样口径。
"""
import argparse
import collections
import hashlib
import json
import pathlib
import re
import zipfile

from . import correspondence_map

_PATH_RE = re.compile(rb'"path":\s*"([^"]+)"')
_CALL_MARK = (b'"node_kind": "Call"', b'"node_kind": "Invoke"')
_SHAPE_FORMS = {'call_of_call': 'chained_call', 'index_call': 'dynindex'}


def _file_sha(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest()


def _matches(call, row):
    """位置字段一致性：span + 形状字段（形状不同就查对应字段）。"""
    if row.get('span') != call['stmt_line']:
        return False
    callee = row.get('callee') or {}
    shape = call['shape']
    if shape in ('field_call', 'invoke'):
        if callee.get('method') != call['method']:
            return False
        if call.get('receiver_kind') == 'name':
            return (callee.get('form') == 'field'
                    and callee.get('receiver_lexical') == call['receiver'])
        return True  # 非名字接收者：形状字段只作观察，不参与对应判据
    if shape == 'name_call':
        return callee.get('method') == call['method']
    if shape in _SHAPE_FORMS:
        return callee.get('form') == _SHAPE_FORMS[shape]
    return True


def run(zip_path, ledger_path, out_dir, limit=None, progress=None):
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    archive = zipfile.ZipFile(zip_path)
    totals = collections.Counter()
    diffs = []
    state = {'path': None, 'rows': [], 'scripts': 0}

    def flush():
        path, rows = state['path'], state['rows']
        state['rows'] = []
        if path is None:
            return
        if limit is not None and state['scripts'] >= limit:
            return
        state['scripts'] += 1
        try:
            src = archive.read(path).decode('utf-8', errors='replace')
        except KeyError:
            totals['missing_source_script'] += 1
            return
        mapped = correspondence_map.map_tree(src)
        mine = {call['ptr']: call for call in mapped['calls']}
        theirs = {row['ptr']: row for row in rows
                  if row.get('node_kind') in ('Call', 'Invoke')}
        totals['scripts'] += 1
        totals['mapped'] += len(mine)
        totals['ledger_calls'] += len(theirs)
        for call in mine.values():
            totals['shape:' + call['shape']] += 1
        both = set(mine) & set(theirs)
        totals['matched'] += len(both)
        for ptr in both:
            call, row = mine[ptr], theirs[ptr]
            if call.get('shape') in ('field_call', 'invoke')                     and call.get('receiver_kind') != 'name':
                key = f"{call.get('receiver_kind')}->{row.get('callee', {}).get('form')}"
                totals['receiver_form:' + key] += 1
            if not _matches(call, row):
                totals['field_mismatch'] += 1
                if len(diffs) < 200:
                    diffs.append({'kind': 'field', 'path': path, 'ptr': ptr,
                                  'call': mine[ptr], 'row': theirs[ptr]})
        missing = set(mine) - set(theirs)
        extra = set(theirs) - set(mine)
        totals['unmatched_source'] += len(missing)
        totals['unmatched_ledger'] += len(extra)
        if missing or extra:
            totals['scripts_with_diff'] += 1
            if len(diffs) < 200:
                for ptr in list(missing)[:2]:
                    diffs.append({'kind': 'source_only', 'path': path,
                                  'ptr': ptr, 'call': mine[ptr]})
                for ptr in list(extra)[:2]:
                    diffs.append({'kind': 'ledger_only', 'path': path,
                                  'ptr': ptr, 'row': theirs[ptr]})
        if progress and totals['scripts'] % 1000 == 0:
            progress(f"scripts {totals['scripts']}")

    digest = hashlib.sha256()
    lines = 0
    with open(ledger_path, 'rb') as stream:
        for raw in stream:
            digest.update(raw)
            lines += 1
            match = _PATH_RE.search(raw)
            if match is None:
                continue
            path = match.group(1).decode('utf-8')
            if path != state['path']:
                flush()
                state['path'] = path
            if any(mark in raw for mark in _CALL_MARK):
                state['rows'].append(json.loads(raw.decode('utf-8')))
    flush()
    payload = {'inputs': {'zip': str(zip_path), 'zip_sha256': _file_sha(zip_path),
                          'ledger': str(ledger_path),
                          'ledger_sha256': digest.hexdigest(),
                          'ledger_lines': lines},
               'totals': dict(sorted(totals.items())),
               'difference_samples': diffs}
    (out / 'summary.json').write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')
    return payload


def main(argv=None):
    parser = argparse.ArgumentParser(description='全池 Call/Invoke 对应核验')
    parser.add_argument('--zip', default='D:/software/MDPro3/Data/script.zip')
    parser.add_argument('--ledger',
                        default='script_model/_out/completeness_final/'
                                'node_ledger.jsonl')
    parser.add_argument('--out', required=True)
    parser.add_argument('--limit', type=int, default=None)
    args = parser.parse_args(argv)
    summary = run(args.zip, args.ledger, args.out, args.limit, progress=print)
    print(json.dumps(summary['totals'], ensure_ascii=False, sort_keys=True))


if __name__ == '__main__':
    main()
