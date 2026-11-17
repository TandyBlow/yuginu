# -*- coding: utf-8 -*-
"""ledger_status_consistency — `not_applicable` 与 closure 交付的交叉核验。

总账 20,161 条 `translated` 的完成记录指向 `v8_atoms` 工件（不是 closure 交付），
因此它们**不应**出现在 `pool_delivery_full9` 里；本片把这一点记为观察。
本片的失败判据只有一条：`not_applicable`（27,016 条）**不得**在 closure 交付里
出现同 id 记录。open（gap/unproven）不约束。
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


def run(ledger_path, delivery_dir, out_dir):
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    translated, not_applicable = set(), set()
    totals = collections.Counter()
    for raw in open(ledger_path, 'rb'):
        if b'"translation"' not in raw:
            continue
        row = json.loads(raw.decode('utf-8'))
        for entry in row.get('translation') or []:
            if entry.get('status') == 'translated':
                translated.add(entry.get('id'))
            elif entry.get('status') == 'not_applicable':
                not_applicable.add(entry.get('id'))
    totals['translated'] = len(translated)
    totals['not_applicable'] = len(not_applicable)
    found_translated, found_na = set(), set()
    records = pathlib.Path(delivery_dir) / 'records'
    for target in sorted(records.iterdir()):
        if target.suffix != '.jsonl':
            continue
        with target.open('rb') as stream:
            for raw in stream:
                if not raw.strip():
                    continue
                rid = json.loads(raw.decode('utf-8')).get('id')
                totals['records'] += 1
                if rid in translated:
                    found_translated.add(rid)
                if rid in not_applicable:
                    found_na.add(rid)
    totals['translated_in_closure'] = len(found_translated)
    totals['C25_not_applicable_record'] = len(found_na)
    payload = {'inputs': {'ledger': str(ledger_path),
                          'ledger_sha256': _file_sha(ledger_path),
                          'delivery': str(delivery_dir)},
               'totals': dict(sorted(totals.items())),
               'samples': sorted(found_na)[:20]}
    (out / 'summary.json').write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')
    return payload


def main(argv=None):
    parser = argparse.ArgumentParser(description='总账 closed 状态 vs 交付记录')
    parser.add_argument('--ledger',
                        default='script_model/_out/completeness_final/'
                                'node_ledger.jsonl')
    parser.add_argument('--delivery',
                        default='script_model/_out/pool_delivery_full9')
    parser.add_argument('--out', required=True)
    args = parser.parse_args(argv)
    summary = run(args.ledger, args.delivery, args.out)
    print(json.dumps(summary['totals'], ensure_ascii=False, sort_keys=True))


if __name__ == '__main__':
    main()
