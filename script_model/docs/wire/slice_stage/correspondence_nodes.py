# -*- coding: utf-8 -*-
"""correspondence_nodes — 全池「源码节点 ↔ 账本行」对应（Call/Invoke 之外的所有节点）。

账本里 `/functions/...` 与 `/top_body/...` 下的行都必须能由独立映射在**同一指针**
上找到同 kind、同 span 的源码节点。`/effects/...`（EffectRecord）与 `/source`
（SourceRef）是合成记录，不在本片。

方向 B（源码节点 → 账本行）只对**账本实际登记过的 kind** 计数；没有行的节点是
覆盖观察，不是对应失败。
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
LEDGERED = frozenset({'Invoke', 'BinOp', 'Call', 'LocalAssign', 'ReturnStep',
                      'IfStep', 'Assign', 'WhileStep', 'ForInStep',
                      'ForNumStep', 'FuncLit', 'GotoStep', 'LabelStep',
                      'RepeatStep'})


def _file_sha(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest()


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
        mine = {}
        for node in mapped['nodes']:
            mine.setdefault(node['ptr'], node)
        totals['scripts'] += 1
        totals['mapped_nodes'] += len(mine)
        ledgered = set()
        for row in rows:
            ptr = row.get('ptr') or ''
            if not (ptr.startswith('/functions/') or
                    ptr.startswith('/top_body/')):
                continue
            kind = row.get('node_kind')
            ledgered.add(kind)
            totals['ledger_rows'] += 1
            totals['ledger:' + str(kind)] += 1
            node = mine.get(ptr)
            if node is None:
                totals['unmatched_ledger'] += 1
                totals['unmatched:' + str(kind)] += 1
                if len(diffs) < 300:
                    diffs.append({'kind': 'ledger_only', 'path': path,
                                  'ptr': ptr, 'node_kind': kind,
                                  'span': row.get('span')})
                continue
            totals['matched'] += 1
            if node['v2_kind'] != kind:
                totals['kind_mismatch'] += 1
                totals['kind_mismatch:' + str(kind) + '->' +
                       node['v2_kind']] += 1
                if len(diffs) < 300:
                    diffs.append({'kind': 'kind', 'path': path, 'ptr': ptr,
                                  'ledger_kind': kind,
                                  'source_kind': node['v2_kind']})
            elif row.get('span') != node['line']:
                totals['span_mismatch'] += 1
                if len(diffs) < 300:
                    diffs.append({'kind': 'span', 'path': path, 'ptr': ptr,
                                  'node_kind': kind, 'line': node['line'],
                                  'span': row.get('span')})
        for node in mine.values():
            if node['v2_kind'] in LEDGERED:
                totals['source_' + node['v2_kind']] += 1
        if progress and totals['scripts'] % 2000 == 0:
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
    parser = argparse.ArgumentParser(description='全池节点对应核验')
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
