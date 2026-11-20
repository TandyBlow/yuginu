# -*- coding: utf-8 -*-
"""target_refs_existence — `evidence.target_refs[].key` 是否真实存在于冻结账本（只读）。

`delivery_target_audit` 只核 `target_refs` 的键集/枚举/类型；本片核引用键的存在性：
按 ref 的 `path` 收集 key，流式读账本 `translation[].id`，未命中的 key 如实报告。
"""
import argparse
import collections
import json
import pathlib
import re


def shape_of(key, path):
    if not (key or '').startswith((path or '') + '#'):
        return 'other'
    rest = key[len(path) + 1:]
    if re.fullmatch(r'/functions/[^/]+', rest):
        return 'function_root'
    if re.fullmatch(r'/effects/\d+', rest):
        return 'effect_row'
    if '#' in rest:
        return 'instance_id'
    return 'other_ptr' if rest.startswith('/') else 'other'


def collect(delivery_dir):
    refs = collections.defaultdict(set)
    totals = collections.Counter()
    records = pathlib.Path(delivery_dir) / 'records'
    for target in sorted(records.iterdir()):
        if target.suffix != '.jsonl':
            continue
        with target.open(encoding='utf-8') as stream:
            for line in stream:
                record = json.loads(line)
                totals['records'] += 1
                for ref in (record.get('evidence') or {}).get(
                        'target_refs') or []:
                    totals['refs'] += 1
                    totals['shape_' + shape_of(ref.get('key'),
                                               ref.get('path'))] += 1
                    totals['ptr_' + ('same' if str(
                        ref.get('key') or '').rpartition('#')[2] ==
                        (ref.get('ptr') or '') else 'diff')] += 1
                    refs[ref.get('path')].add(ref.get('key'))
    return refs, totals


def check(refs, ledger_path):
    pending = {path: set(keys) for path, keys in refs.items()}
    with open(ledger_path, encoding='utf-8') as stream:
        for line in stream:
            row = json.loads(line)
            path = row.get('path')
            if path not in pending:
                continue
            for item in row.get('translation') or []:
                pending[path].discard(item.get('id'))
    missing = {path: sorted(keys) for path, keys in pending.items() if keys}
    return missing


def run(delivery_dir, ledger_path, out_dir):
    refs, totals = collect(delivery_dir)
    totals['paths'] = len(refs)
    totals['distinct_ref_keys'] = sum(len(keys) for keys in refs.values())
    missing = check(refs, ledger_path)
    totals['missing_paths'] = len(missing)
    totals['missing_keys'] = sum(len(keys) for keys in missing.values())
    payload = {'inputs': {'delivery': str(delivery_dir),
                          'ledger': str(ledger_path)},
               'totals': dict(sorted(totals.items())),
               'missing': {path: keys[:5] for path, keys in
                           list(missing.items())[:50]}}
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / 'summary.json').write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')
    return payload


def main(argv=None):
    parser = argparse.ArgumentParser(description='target_refs 键存在性')
    parser.add_argument('--delivery',
                        default='script_model/_out/pool_delivery_full9')
    parser.add_argument('--ledger',
                        default='script_model/_out/completeness_final/'
                                'node_ledger.jsonl')
    parser.add_argument('--out', required=True)
    args = parser.parse_args(argv)
    summary = run(args.delivery, args.ledger, args.out)
    print(json.dumps(summary['totals'], ensure_ascii=False, sort_keys=True))


if __name__ == '__main__':
    main()
