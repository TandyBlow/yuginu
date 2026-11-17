# -*- coding: utf-8 -*-
"""unrecorded_positions_verify — 对剩余未记录位点逐位置核账本与交付（只读）。

覆盖 `coverage_attribution` 报出的小族位点：
- `O-DURATION`/`O-LIMIT`/`O-OPERATION`：账本是否有该义务 gap、交付是否无记录；
- `O-IDENT`/`O-REG`：账本是否根本没有对应义务（源码语义不在账本）。
每个位点用独立映射找到具体调用指针，不只看桶样例。
"""
import argparse
import collections
import json
import pathlib
import zipfile

from . import correspondence_map, full_pool_content as fpc
from . import source_obligations
from .correspondence_source import constant_names

FAMILY_METHOD = {'O-DURATION': 'SetReset', 'O-LIMIT': 'SetCountLimit',
                 'O-OPERATION': 'SetOperation', 'O-IDENT': 'CreateEffect',
                 'O-REG': 'RegisterEffect'}
OWED = ('gap', 'unproven')


def classify(family, obligations, present):
    status = obligations.get(family)
    if family in ('O-IDENT', 'O-REG'):
        if status is None:
            return 'not_in_ledger'
        if present:
            return 'record_present'
        return 'owed_missing' if status in OWED else 'other_status'
    if present:
        return 'record_present'
    if status is None:
        return 'obligation_absent'
    return 'owed_missing' if status in OWED else 'other_status'


def _statement_key(ptr):
    return source_obligations._statement_key(ptr)


def process(path, src, records, rows, consts):
    view = fpc.load_view(src)
    sites = source_obligations.enumerate_sites(view)
    covered = collections.defaultdict(set)
    for record in records:
        family = record.get('obligation')
        key = (source_obligations._identity_creation_key(record)
               if family == 'O-IDENT' else
               source_obligations._record_key(record))
        if key is not None:
            covered[family].add(key)
    mapped = correspondence_map.map_tree(src, consts)
    by_site = collections.defaultdict(list)
    for call in mapped['calls']:
        key = _statement_key(call['ptr'])
        if key is not None:
            by_site[(key, call.get('method'))].append(call['ptr'])
    obligations = {}
    for row in rows:
        obligations[row.get('ptr')] = {
            item.get('obligation'): item.get('status')
            for item in row.get('translation') or []}
    present = {((record.get('evidence') or {}).get('source_ptr'),
                record.get('obligation')) for record in records}
    out = {}
    for family, method in FAMILY_METHOD.items():
        uncovered = sites.get(family, set()) - covered.get(family, set())
        if not uncovered:
            continue
        entry = collections.Counter({'sites': len(uncovered)})
        samples = []
        for site in sorted(uncovered):
            calls = by_site.get((site, method)) or []
            if not calls:
                entry['sites_without_call'] += 1
                continue
            entry['calls'] += len(calls)
            for ptr in calls:
                state = classify(family, obligations.get(ptr) or {},
                                 (ptr, family) in present)
                entry[state] += 1
                if state in ('obligation_absent', 'record_present',
                             'other_status') and len(samples) < 20:
                    samples.append({'site': site, 'ptr': ptr,
                                    'state': state})
        out[family] = {'counts': dict(entry), 'samples': samples}
    return out


def run(delivery_dir, ledger_path, zip_path, out_dir, limit=None):
    archive = zipfile.ZipFile(zip_path)
    consts = constant_names(archive.read('script/constant.lua').decode(
        'utf-8', errors='replace'))
    base = pathlib.Path(delivery_dir)
    delivery_paths = {}
    for item in sorted((base / 'records').glob('*.jsonl')):
        delivery_paths['script/' + item.name[:-len('.jsonl')]] = item
    totals = collections.defaultdict(collections.Counter)
    samples = collections.defaultdict(list)
    done = 0

    def flush(path, rows):
        nonlocal done
        item = delivery_paths.get(path)
        if item is None:
            return
        if limit is not None and done >= limit:
            return
        done += 1
        records = [json.loads(line) for line in
                   item.read_text(encoding='utf-8').splitlines()]
        result = process(path, archive.read(path).decode('utf-8', 'replace'),
                         records, rows, consts)
        for family, entry in result.items():
            for key, value in entry['counts'].items():
                totals[family][key] += value
            for sample in entry['samples']:
                if len(samples[family]) < 20:
                    samples[family].append(sample)

    state = {'path': None, 'rows': []}
    with open(ledger_path, encoding='utf-8') as stream:
        for line in stream:
            row = json.loads(line)
            if row.get('path') != state['path']:
                if state['path'] is not None:
                    flush(state['path'], state['rows'])
                state['path'] = row.get('path')
                state['rows'] = []
            state['rows'].append(row)
    if state['path'] is not None:
        flush(state['path'], state['rows'])
    payload = {'inputs': {'delivery': str(delivery_dir),
                          'ledger': str(ledger_path), 'zip': str(zip_path)},
               'families': {family: {'counts': dict(totals[family]),
                                     'samples': samples[family]}
                            for family in totals}}
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / 'summary.json').write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')
    return payload


def main(argv=None):
    parser = argparse.ArgumentParser(description='未记录位点逐位置核验')
    parser.add_argument('--delivery',
                        default='script_model/_out/pool_delivery_full9')
    parser.add_argument('--ledger',
                        default='script_model/_out/completeness_final/'
                                'node_ledger.jsonl')
    parser.add_argument('--zip', default='D:/software/MDPro3/Data/script.zip')
    parser.add_argument('--out', required=True)
    parser.add_argument('--limit', type=int, default=None)
    args = parser.parse_args(argv)
    summary = run(args.delivery, args.ledger, args.zip, args.out, args.limit)
    print(json.dumps(summary['families'], ensure_ascii=False, sort_keys=True))


if __name__ == '__main__':
    main()
