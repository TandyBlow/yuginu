# -*- coding: utf-8 -*-
"""verify_pool_preview — 校验全池认领预览件与冻结总账逐卡一致。

预览件不是闭合交付，但它的每个数字都必须能由总账独立重算：本核验器只读
冻结总账（按 manifest SHA 定位）与预览目录，逐卡比对
  ①脚本集合完全一致；②instances_total = 该脚本开放实例数；
  ③claimed+unclaimed = instances_total；④by_family 逐义务总数与总账一致；
  ⑤unclaimed_samples 里的键都是该脚本真实的开放实例且义务相符；
  ⑥没有构造异常（error 必须为空）。
exit 0=全部成立。
"""
import argparse
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
LEDGER = (ROOT / '_out/completeness_fix_f40264b/node_ledger.jsonl',
          ROOT / '_out/completeness_final/node_ledger.jsonl')
SKIP = {'progress'}


def sha_file(path):
    import hashlib
    digest = hashlib.sha256()
    with open(path, 'rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest()


def resolve_ledger():
    pin = json.loads((pathlib.Path(LEDGER[0]).parent / 'artifact_manifest.json')
                     .read_text(encoding='utf-8'))['node_ledger.jsonl']
    for cand in LEDGER:
        if cand.is_file() and sha_file(cand) == pin:
            return cand
    raise SystemExit('ledger_artifact_missing')


def ledger_facts():
    """逐脚本：开放实例总数、按义务计数、开放键→义务。"""
    facts = {}
    with open(resolve_ledger(), encoding='utf-8') as stream:
        for line in stream:
            row = json.loads(line)
            entry = facts.setdefault(row['path'], {'total': 0, 'by': {},
                                                   'keys': {}})
            for inst in row['translation']:
                if inst['status'] not in ('gap', 'unproven'):
                    continue
                entry['total'] += 1
                entry['by'][inst['obligation']] = \
                    entry['by'].get(inst['obligation'], 0) + 1
                entry['keys'][inst['id']] = inst['obligation']
    return facts


def load_preview(directory):
    rows = {}
    path = pathlib.Path(directory) / 'pool_preview.jsonl'
    with path.open(encoding='utf-8') as stream:
        for line in stream:
            row = json.loads(line)
            rows[row['path']] = row
    summary = json.loads((pathlib.Path(directory) / 'pool_preview.json')
                         .read_text(encoding='utf-8'))
    return rows, summary


def check_card(path, row, fact):
    out = []
    if row['instances_total'] != fact['total']:
        out.append(f'{path}: instances_total {row["instances_total"]} != '
                   f'{fact["total"]}')
    if row['claimed'] + row['unclaimed'] != row['instances_total']:
        out.append(f'{path}: claimed+unclaimed != total')
    for obligation, counts in row['by_family'].items():
        want = fact['by'].get(obligation, 0)
        if counts['total'] != want:
            out.append(f'{path}: {obligation} total {counts["total"]} != {want}')
        if counts['claimed'] + counts['unclaimed'] != counts['total']:
            out.append(f'{path}: {obligation} split != total')
    for obligation, keys in row['unclaimed_samples'].items():
        for key in keys:
            if fact['keys'].get(key) != obligation:
                out.append(f'{path}: sample {key} not an open {obligation} key')
    if row.get('error') is not None:
        out.append(f'{path}: driver error {row["error"]}')
    return out


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('directory')
    parser.add_argument('--limit', type=int, default=20)
    args = parser.parse_args(argv)
    facts = ledger_facts()
    rows, summary = load_preview(args.directory)
    failures = []
    for path in sorted(set(facts) - set(rows))[:args.limit]:
        failures.append(f'missing card {path}')
    for path in sorted(set(rows) - set(facts))[:args.limit]:
        failures.append(f'extra card {path}')
    for path in sorted(set(rows) & set(facts)):
        failures.extend(check_card(path, rows[path], facts[path]))
    totals = {'scripts': len(rows),
              'instances_total': sum(r['instances_total'] for r in rows.values()),
              'claimed': sum(r['claimed'] for r in rows.values()),
              'unclaimed': sum(r['unclaimed'] for r in rows.values())}
    for key, value in totals.items():
        if summary.get(key) != value:
            failures.append(f'summary {key} {summary.get(key)} != {value}')
    print(f'pool-preview: scripts={totals["scripts"]} '
          f'sites={totals["instances_total"]} claimed={totals["claimed"]} '
          f'unclaimed={totals["unclaimed"]}')
    print(f'failures={failures[:5] or "none"} count={len(failures)}')
    return 1 if failures else 0


if __name__ == '__main__':
    sys.exit(main())
