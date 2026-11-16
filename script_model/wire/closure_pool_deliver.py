# -*- coding: utf-8 -*-
"""closure_pool_deliver — 全池逐卡「记录交付」（真实记录，不折叠、不宣告闭合）。

逐脚本分派既有构造器（与试点同一批，不新增判据），把已认领实例的记录按卡
写到 `records/<name>.jsonl`，并写：
- `manifest.jsonl`：逐卡一行（path、记录数、逐义务计数、文件 sha256、字节数）
- `summary.json`：总量与清单摘要

边界：这里**不**写 closure_cards/closure_run（那是试点冻结合同的产物格式，
池级折叠与验收标准属于待裁定项）；也不对任何卡宣告 closed —— 卡的闭合判定
留给折叠阶段与裁定后的判据。
"""
import hashlib
import json
import pathlib
import time

from . import closure_pool, closure_run, closure_v2


def _slug(path):
    return path.replace('script/', '').replace('/', '__')


def _write_records(target, records):
    lines = [json.dumps(records[k], ensure_ascii=False, sort_keys=True)
             for k in sorted(records)]
    blob = ('\n'.join(lines) + '\n').encode('utf-8') if lines else b''
    target.write_bytes(blob)
    return hashlib.sha256(blob).hexdigest(), len(blob)


def deliver(out_dir, wanted=None, progress=500, heartbeat=10.0):
    rules, versions = closure_pool.setup()
    out = pathlib.Path(out_dir)
    (out / 'records').mkdir(parents=True, exist_ok=True)
    cards = 0
    totals = {'records': 0, 'instances': 0, 'claimed': 0, 'unclaimed': 0}
    by_family = {}
    manifest_sha = hashlib.sha256()
    started = time.monotonic()
    last_report = started
    checkpoint = out / 'progress.json'
    with (out / 'manifest.jsonl').open('w', encoding='utf-8',
                                       newline='\n') as manifest:
        for path, rows in closure_pool._ledger_groups(wanted):
            closure_v2._cache.clear()
            card = closure_pool._card_row(path, rows, rules, versions)
            index = {(row['path'], row['ptr']): row for row in rows}
            records = {}
            for row, inst in closure_pool._open_instances(rows):
                if inst['obligation'] == 'O-FIDELITY':
                    continue
                for record in closure_run._dispatch(row, rules, index,
                                                    versions):
                    records[record['id']] = record
            digest, size = _write_records(
                out / 'records' / f'{_slug(path)}.jsonl', records)
            line = {'path': path, 'script_sha256': rows[0]['source_sha256'],
                    'records': len(records), 'bytes': size,
                    'sha256': digest,
                    'by_family': {family: counts['claimed'] for family, counts
                                  in sorted(card['by_family'].items())
                                  if counts['claimed']}}
            manifest.write(json.dumps(line, ensure_ascii=False,
                                      sort_keys=True) + '\n')
            manifest_sha.update(json.dumps(line, ensure_ascii=False,
                                           sort_keys=True).encode('utf-8'))
            cards += 1
            totals['records'] += len(records)
            totals['instances'] += card['instances_total']
            totals['claimed'] += card['claimed']
            totals['unclaimed'] += card['unclaimed']
            for family, counts in card['by_family'].items():
                acc = by_family.setdefault(family, {'total': 0, 'claimed': 0,
                                                    'unclaimed': 0})
                for key in acc:
                    acc[key] += counts[key]
            now = time.monotonic()
            if cards % progress == 0 or now - last_report >= heartbeat:
                last_report = now
                elapsed = round(now - started, 1)
                print(f'progress {cards} cards {totals["records"]} records '
                      f'{elapsed}s', flush=True)
                checkpoint.write_text(
                    json.dumps({'cards': cards,
                                'records': totals['records'],
                                'elapsed_s': elapsed},
                               ensure_ascii=False, sort_keys=True),
                    encoding='utf-8')
    payload = {'schema': 'closure-pool-delivery-v1',
               'status': 'records-only-no-closure-claim',
               'contract_versions': versions,
               'cards': cards, 'totals': totals,
               'manifest_sha256': manifest_sha.hexdigest(),
               'by_family': dict(sorted(by_family.items()))}
    (out / 'summary.json').write_text(
        json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=1)
        + '\n', encoding='utf-8', newline='\n')
    print(f'cards={cards} records={totals["records"]} '
          f'claimed={totals["claimed"]} unclaimed={totals["unclaimed"]}')
    return 0
