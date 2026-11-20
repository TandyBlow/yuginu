# -*- coding: utf-8 -*-
"""manifest_family_audit — manifest `by_family` 与逐卡实际记录数逐族对账（只读）。

`verify_pool_delivery.py` 只核 `by_family` 之和 == 记录数，不核逐族计数是否与文件内
实际义务分布一致（补偿性错配可通过求和检查）。本片逐卡逐族对账。
"""
import argparse
import collections
import json
import pathlib


def run(delivery_dir, out_dir):
    base = pathlib.Path(delivery_dir)
    manifest = {}
    with (base / 'manifest.jsonl').open(encoding='utf-8') as stream:
        for line in stream:
            row = json.loads(line)
            manifest[row['path']] = row
    totals = collections.Counter()
    mismatches = []
    for target in sorted((base / 'records').iterdir()):
        if target.suffix != '.jsonl':
            continue
        path = 'script/' + target.name[:-len('.jsonl')]
        actual = collections.Counter()
        with target.open(encoding='utf-8') as stream:
            for line in stream:
                actual[json.loads(line)['obligation']] += 1
        totals['cards'] += 1
        row = manifest.get(path)
        if row is None:
            totals['missing_manifest'] += 1
            continue
        want = row.get('by_family') or {}
        totals['families_checked'] += len(set(want) | set(actual))
        diff = {key: (want.get(key, 0), actual.get(key, 0))
                for key in set(want) | set(actual)
                if want.get(key, 0) != actual.get(key, 0)}
        if diff:
            totals['mismatch_cards'] += 1
            totals['mismatch_families'] += len(diff)
            if len(mismatches) < 50:
                mismatches.append({'path': path, 'diff': diff})
    payload = {'inputs': {'delivery': str(delivery_dir)},
               'totals': dict(sorted(totals.items())),
               'mismatches': mismatches}
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / 'summary.json').write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')
    return payload


def main(argv=None):
    parser = argparse.ArgumentParser(description='manifest by_family 对账')
    parser.add_argument('--delivery',
                        default='script_model/_out/pool_delivery_full9')
    parser.add_argument('--out', required=True)
    args = parser.parse_args(argv)
    summary = run(args.delivery, args.out)
    print(json.dumps(summary['totals'], ensure_ascii=False, sort_keys=True))


if __name__ == '__main__':
    main()
