# -*- coding: utf-8 -*-
"""struct_call_names — 全池 Call/Invoke 结构载荷 name 字段对账（只读）。

`struct_slot` 的 `name` 字段在 Call/Invoke 行应等于账本行的被调名：
Invoke → `callee.method`；Call → `callee.name`。现有全池节点核验只比 `node_kind` 与位置；
C7 只在切片 S 比 name。本片把 name 对账扩到全池，并确认 literal/const_ref/op 为空。
"""
import argparse
import collections
import json
import pathlib


def run(delivery_dir, ledger_path, out_dir):
    base = pathlib.Path(delivery_dir) / 'records'
    totals = collections.Counter()
    samples = []
    state = {'path': None, 'rows': []}

    def flush():
        path, rows = state['path'], state['rows']
        state['rows'] = []
        if path is None:
            return
        item = base / (path.split('/')[-1] + '.jsonl')
        if not item.exists():
            return
        struct = {}
        with item.open(encoding='utf-8') as stream:
            for line in stream:
                record = json.loads(line)
                for rep in record.get('representations') or []:
                    if rep.get('kind') == 'struct_slot':
                        struct[record['evidence']['source_ptr']] = (
                            rep.get('payload') or {})
        for row in rows:
            kind = row.get('node_kind')
            if kind not in ('Call', 'Invoke'):
                continue
            payload = struct.get(row.get('ptr'))
            if payload is None:
                continue
            totals['rows'] += 1
            callee = row.get('callee') or {}
            want = (callee.get('method') if kind == 'Invoke'
                    else callee.get('name'))
            if payload.get('name') != want:
                totals['name_mismatch'] += 1
                if len(samples) < 30:
                    samples.append({'path': path, 'ptr': row.get('ptr'),
                                    'kind': kind, 'want': want,
                                    'got': payload.get('name')})
            for field in ('literal', 'const_ref', 'op'):
                if payload.get(field) is not None:
                    totals['nonnull_' + field] += 1

    with open(ledger_path, encoding='utf-8') as stream:
        for line in stream:
            row = json.loads(line)
            if row.get('path') != state['path']:
                flush()
                state['path'] = row.get('path')
            state['rows'].append(row)
    flush()
    payload = {'inputs': {'delivery': str(delivery_dir),
                          'ledger': str(ledger_path)},
               'totals': dict(sorted(totals.items())),
               'samples': samples}
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / 'summary.json').write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')
    return payload


def main(argv=None):
    parser = argparse.ArgumentParser(description='结构载荷 name 全池对账')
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
