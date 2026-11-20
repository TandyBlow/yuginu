# -*- coding: utf-8 -*-
"""correspondence_slots — 全池 O-DURATION / O-LIMIT 内容核验。

O-DURATION：`SetReset(mask[,count])` 的 `mask_members` 必须等于源码 mask 表达式里
**常量名按源码顺序**的列表；`count` 只在第二实参是整数字面量时可比。
O-LIMIT：`SetCountLimit(count[,code])` 的 `count` 比第一实参；`code_expr` 的
`ptr` 必须是 `args/1`，`const_ref` 只用于常量名，其余一律 `expr`。
其它情况如实未判（不猜）。
"""
import argparse
import collections
import hashlib
import json
import pathlib
import zipfile

from . import correspondence_map

_MARKS = (b'"obligation": "O-DURATION"', b'"obligation": "O-LIMIT"',
          b'"obligation":"O-DURATION"', b'"obligation":"O-LIMIT"')
from .correspondence_slots_check import MAPS, _check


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
    paths = sorted(name for name in archive.namelist()
                   if name.endswith('.lua'))
    totals = collections.Counter()
    samples = []
    done = 0
    for path in paths:
        if limit is not None and done >= limit:
            break
        done += 1
        try:
            raw = archive.read(path)
        except KeyError:
            totals['missing_source_script'] += 1
            continue
        mapped = correspondence_map.map_tree(
            raw.decode('utf-8', errors='replace'), consts)
        by_ptr = {call['ptr']: call for call in mapped['calls']}
        totals['scripts'] += 1
        for record in _records(delivery_dir, path):
            ptr = (record.get('evidence') or {}).get('source_ptr')
            call = by_ptr.get(ptr)
            if call is None:
                totals['slot_ptr_not_call'] += 1
                continue
            totals['records'] += 1
            before = (totals['C12_mask_mismatch'], totals['C12_count_mismatch'],
                      totals['C12_limit_count_mismatch'],
                      totals['C12_limit_code_missing'],
                      totals['C12_limit_code_kind'],
                      totals['C12_limit_code_value'])
            _check(record, call, consts,
                   hashlib.sha256(raw).hexdigest(), totals)
            after = (totals['C12_mask_mismatch'], totals['C12_count_mismatch'],
                     totals['C12_limit_count_mismatch'],
                     totals['C12_limit_code_missing'],
                     totals['C12_limit_code_kind'],
                     totals['C12_limit_code_value'])
            if after != before and len(samples) < 50:
                samples.append({'path': path, 'ptr': ptr,
                                'obligation': record.get('obligation'),
                                'method': call.get('method')})
        if progress and done % 2000 == 0:
            progress(f"scripts {done}")
    payload = {'inputs': {'zip': str(zip_path), 'zip_sha256': _file_sha(zip_path),
                          'ledger': str(ledger_path),
                          'ledger_sha256': _file_sha(ledger_path),
                          'delivery': str(delivery_dir)},
               'totals': dict(sorted(totals.items())),
               'samples': samples}
    (out / 'summary.json').write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')
    return payload


def main(argv=None):
    parser = argparse.ArgumentParser(description='全池 O-DURATION/O-LIMIT 核验')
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
