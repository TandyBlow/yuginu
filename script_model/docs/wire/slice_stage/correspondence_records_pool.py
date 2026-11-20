# -*- coding: utf-8 -*-
"""correspondence_records_pool — 全池交付记录 → 账本实例（C11 的全池版）。

只查 `records → ledger`：每条交付记录的 `id` 必须出现在冻结总账的
`translation[].id` 中，且 `evidence.source_ptr` 等于该实例所在行的 ptr、
`obligation` 等于实例的义务码；同一 id 不得出现两次。不查
`ledger → records`（未认领缺口由缺口账登记，不在此判为失败）。

这是可追溯性/反凭空记录审计，不是内容语义验收。
"""
import argparse
import collections
import hashlib
import json
import pathlib


def _file_sha(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest()


def _ledger_index(ledger_path, progress=None):
    index, duplicates = {}, set()
    lines = 0
    with open(ledger_path, encoding='utf-8') as stream:
        for line in stream:
            lines += 1
            row = json.loads(line)
            path, ptr = row.get('path'), row.get('ptr')
            for inst in row.get('translation') or []:
                iid = inst.get('id')
                if iid in index:
                    duplicates.add(iid)
                index[iid] = (path, ptr, inst.get('obligation'))
            if progress and lines % 200000 == 0:
                progress(f'ledger {lines} rows {len(index)} instances')
    return index, duplicates, lines


def run(ledger_path, delivery_dir, out_dir, progress=None):
    index, ledger_dupes, lines = _ledger_index(ledger_path, progress)
    totals = collections.Counter()
    samples = []
    seen = set()
    records = pathlib.Path(delivery_dir) / 'records'
    for item in sorted(records.iterdir()):
        if item.suffix != '.jsonl':
            continue
        with item.open(encoding='utf-8') as stream:
            for line in stream:
                rec = json.loads(line)
                totals['records'] += 1
                iid = rec.get('id')
                if iid in seen:
                    totals['duplicate_record'] += 1
                    if len(samples) < 30:
                        samples.append({'id': iid, 'exit': 'C11_record_multiple'})
                    continue
                seen.add(iid)
                if iid not in index:
                    totals['unmatched'] += 1
                    if len(samples) < 30:
                        samples.append({'id': iid, 'exit': 'C11_record_without_row'})
                    continue
                _path, ptr, obligation = index[iid]
                exits = []
                if (rec.get('evidence') or {}).get('source_ptr') != ptr:
                    exits.append('C11_record_ptr_mismatch')
                if rec.get('obligation') != obligation:
                    exits.append('C11_record_obligation_mismatch')
                if exits:
                    totals['mismatched'] += 1
                    if len(samples) < 30:
                        samples.append({'id': iid, 'exit': exits})
                else:
                    totals['matched'] += 1
    payload = {
        'inputs': {'ledger': str(ledger_path),
                   'ledger_sha256': _file_sha(ledger_path),
                   'ledger_lines': lines,
                   'delivery': str(delivery_dir)},
        'ledger_instances': len(index),
        'ledger_duplicate_ids': sorted(ledger_dupes)[:30],
        'ledger_duplicate_count': len(ledger_dupes),
        'totals': dict(sorted(totals.items())),
        'samples': samples,
    }
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / 'summary.json').write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')
    return payload


def main(argv=None):
    parser = argparse.ArgumentParser(description='全池记录→账本反向覆盖')
    parser.add_argument('--ledger',
                        default='script_model/_out/completeness_final/'
                                'node_ledger.jsonl')
    parser.add_argument('--delivery',
                        default='script_model/_out/pool_delivery_full9')
    parser.add_argument('--out', required=True)
    args = parser.parse_args(argv)
    summary = run(args.ledger, args.delivery, args.out, progress=print)
    print(json.dumps(summary['totals'], ensure_ascii=False, sort_keys=True))


if __name__ == '__main__':
    main()
