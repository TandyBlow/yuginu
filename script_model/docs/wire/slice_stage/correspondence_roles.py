# -*- coding: utf-8 -*-
"""correspondence_roles — 全池 O-CONDITION / O-TARGET / O-OPERATION / O-COST 内容核验。

记录载荷两类：`handler_function`（函数引用 → definition/params）与
`value_expression`（值 → expr_kind/名字/parent_struct）。逐记录判据在
`correspondence_roles_check`。
"""
import argparse
import collections
import hashlib
import json
import pathlib
import re
import zipfile

from . import (correspondence_map, correspondence_roles_check as check)

_PATH_RE = re.compile(rb'"path":\s*"([^"]+)"')
ROLES = ('O-CONDITION', 'O-TARGET', 'O-OPERATION', 'O-COST')
_MARKS = tuple(f'"obligation": "{role}"'.encode() for role in ROLES) + \
    tuple(f'"obligation":"{role}"'.encode() for role in ROLES)


def _file_sha(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest()


def _records(delivery_dir, path):
    target = pathlib.Path(delivery_dir) / 'records' / (
        path.split('/')[-1] + '.jsonl')
    if not target.exists():
        return []
    with target.open('rb') as stream:
        return [json.loads(raw.decode('utf-8')) for raw in stream
                if any(mark in raw for mark in _MARKS)]


def run(zip_path, ledger_path, delivery_dir, out_dir, limit=None,
        progress=None):
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    archive = zipfile.ZipFile(zip_path)
    from .correspondence_source import constant_names
    consts = constant_names(archive.read('script/constant.lua').decode(
        'utf-8', errors='replace'))
    libraries = check.library_index(archive)
    totals = collections.Counter()
    samples = []
    state = {'path': None, 'rows': [], 'scripts': 0}

    def flush():
        path, rows = state['path'], state['rows']
        state['rows'] = []
        if path is None or (limit is not None and state['scripts'] >= limit):
            return
        state['scripts'] += 1
        try:
            raw = archive.read(path)
        except KeyError:
            totals['missing_source_script'] += 1
            return
        sha = hashlib.sha256(raw).hexdigest()
        mapped = correspondence_map.map_tree(
            raw.decode('utf-8', errors='replace'), consts)
        by_ptr = {call['ptr']: call for call in mapped['calls']}
        index = {row['ptr']: row for row in rows}
        totals['scripts'] += 1
        for record in _records(delivery_dir, path):
            ptr = (record.get('evidence') or {}).get('source_ptr')
            call = by_ptr.get(ptr)
            if call is None:
                totals['role_ptr_not_call'] += 1
                continue
            totals['records'] += 1
            before = sum(value for key, value in totals.items()
                         if key.startswith('C13_'))
            check.check_record(record, index.get(ptr) or {}, call,
                               mapped['functions'], path, sha, totals,
                               libraries)
            after = sum(value for key, value in totals.items()
                        if key.startswith('C13_'))
            if after != before and len(samples) < 50:
                samples.append({'path': path, 'ptr': ptr,
                                'obligation': record.get('obligation'),
                                'method': call.get('method')})
        if progress and totals['scripts'] % 500 == 0:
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
                          'ledger_lines': lines,
                          'delivery': str(delivery_dir)},
               'totals': dict(sorted(totals.items())),
               'samples': samples}
    (out / 'summary.json').write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')
    return payload


def main(argv=None):
    parser = argparse.ArgumentParser(description='角色族内容核验')
    parser.add_argument('--zip', default='D:/software/MDPro3/Data/script.zip')
    parser.add_argument('--ledger',
                        default='script_model/_out/completeness_final/'
                                'node_ledger.jsonl')
    parser.add_argument('--delivery',
                        default='script_model/_out/pool_delivery_full9')
    parser.add_argument('--out', required=True)
    parser.add_argument('--limit', type=int, default=None)
    args = parser.parse_args(argv)
    summary = run(args.zip, args.ledger, args.delivery, args.out, args.limit,
                  progress=print)
    print(json.dumps(summary['totals'], ensure_ascii=False, sort_keys=True))


if __name__ == '__main__':
    main()
