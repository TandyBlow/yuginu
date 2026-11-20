# -*- coding: utf-8 -*-
"""record_keys_audit — 顶记录与 evidence 的键集精确匹配（只读）。

合同 `closure_records_jsonl.fields` 规定 8 个顶字段；`evidence` 规定 3 个键。
现有核验器只查部分值与 `evidence` 两个值，不查键集是否**恰好**相等。本片逐记录核。
"""
import argparse
import collections
import json
import pathlib

RECORD_KEYS = {'id', 'obligation', 'claim', 'basis_id', 'representations',
               'evidence', 'deps', 'contract_versions'}
EVIDENCE_KEYS = {'source_ptr', 'source_sha256', 'target_refs'}


def run(delivery_dir, out_dir):
    totals = collections.Counter()
    samples = []
    records = pathlib.Path(delivery_dir) / 'records'
    for target in sorted(records.iterdir()):
        if target.suffix != '.jsonl':
            continue
        with target.open(encoding='utf-8') as stream:
            for line in stream:
                record = json.loads(line)
                totals['records'] += 1
                keys = set(record)
                if keys != RECORD_KEYS:
                    totals['record_key_mismatch'] += 1
                    if len(samples) < 20:
                        samples.append({'id': record.get('id'),
                                        'missing': sorted(RECORD_KEYS - keys),
                                        'extra': sorted(keys - RECORD_KEYS)})
                evidence = record.get('evidence') or {}
                if set(evidence) != EVIDENCE_KEYS:
                    totals['evidence_key_mismatch'] += 1
    payload = {'inputs': {'delivery': str(delivery_dir)},
               'totals': dict(sorted(totals.items())),
               'samples': samples}
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / 'summary.json').write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')
    return payload


def main(argv=None):
    parser = argparse.ArgumentParser(description='记录键集审计')
    parser.add_argument('--delivery',
                        default='script_model/_out/pool_delivery_full9')
    parser.add_argument('--out', required=True)
    args = parser.parse_args(argv)
    summary = run(args.delivery, args.out)
    print(json.dumps(summary['totals'], ensure_ascii=False, sort_keys=True))


if __name__ == '__main__':
    main()
