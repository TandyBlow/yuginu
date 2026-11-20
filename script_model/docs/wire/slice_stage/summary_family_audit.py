# -*- coding: utf-8 -*-
"""summary_family_audit — summary `by_family` 与 manifest/账本三面对账（只读）。

`summary.json` 的 `by_family` 是认领率口径；现有核验器只核 cards / records 总数。
本片核：claimed == manifest 逐族之和；total == 账本 open（gap+unproven）逐族；
claimed+unclaimed == total。
"""
import argparse
import collections
import json
import pathlib


def run(delivery_dir, ledger_path, out_dir):
    base = pathlib.Path(delivery_dir)
    summary = json.loads((base / 'summary.json').read_text(
        encoding='utf-8')).get('by_family') or {}
    claimed = collections.Counter()
    with (base / 'manifest.jsonl').open(encoding='utf-8') as stream:
        for line in stream:
            for key, value in (json.loads(line).get('by_family') or {}).items():
                claimed[key] += value
    total = collections.Counter()
    with open(ledger_path, encoding='utf-8') as stream:
        for line in stream:
            row = json.loads(line)
            for item in row.get('translation') or []:
                if item.get('status') in ('gap', 'unproven'):
                    total[item.get('obligation')] += 1
    totals = collections.Counter({'families': len(summary)})
    diffs = []
    for key in sorted(set(summary) | set(claimed) | set(total)):
        row = summary.get(key) or {}
        values = (row.get('claimed'), row.get('unclaimed'), row.get('total'))
        if row.get('claimed') != claimed.get(key, 0):
            totals['claimed_mismatch'] += 1
            diffs.append({'family': key, 'claimed': values[0],
                          'manifest': claimed.get(key, 0)})
        if row.get('total') != total.get(key, 0):
            totals['total_mismatch'] += 1
            diffs.append({'family': key, 'total': values[2],
                          'ledger': total.get(key, 0)})
        if row.get('claimed', 0) + row.get('unclaimed', 0) != row.get('total'):
            totals['arithmetic_mismatch'] += 1
    payload = {'inputs': {'delivery': str(delivery_dir),
                          'ledger': str(ledger_path)},
               'totals': dict(sorted(totals.items())),
               'diffs': diffs[:50],
               'claimed_sum': sum(claimed.values()),
               'ledger_open_sum': sum(total.values())}
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / 'summary.json').write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')
    return payload


def main(argv=None):
    parser = argparse.ArgumentParser(description='summary by_family 三面对账')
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
