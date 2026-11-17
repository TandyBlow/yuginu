# -*- coding: utf-8 -*-
"""correspondence_action — 全池 O-ACTION 记录核验（action_ref 的终点与实参）。

判据：
- representation 恰 1 个 `action_ref`，`evidence.source_sha256` 一致；
- 调用终点经冻结合同映射后的 primitive id == `payload.primitive_id`；
- 实参数目/槽号/指针/种类/字面量与源码一致（复用 `correspondence_content._arg_check`）。
终点不在合同、实参是字符串/`nil` 时如实未判。`effect_note`/`reason` 未判。
"""
import argparse
import collections
import hashlib
import json
import pathlib
import zipfile

from . import (correspondence_content, correspondence_data, correspondence_map)
from . import correspondence_dep_check as dep_check

_MARKS = (b'"obligation": "O-ACTION"', b'"obligation":"O-ACTION"')


def _file_sha(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest()


def _records(delivery_dir, path):
    target = pathlib.Path(delivery_dir) / 'records' / (
        path.split('/')[-1] + '.jsonl')
    if not target.exists():
        return []
    with target.open('rb') as stream:
        return [json.loads(raw.decode('utf-8')) for raw in stream
                if any(mark in raw for mark in _MARKS)]


def _check(record, call, maps, sha, totals):
    reps = record.get('representations') or []
    if len(reps) != 1 or reps[0].get('kind') != 'action_ref':
        totals['C17_representation'] += 1
        return
    if (record.get('evidence') or {}).get('source_sha256') != sha:
        totals['C17_sha_mismatch'] += 1
        return
    if call is None:
        totals['C17_call_absent'] += 1
        return
    entry = dep_check.endpoint_id(call, maps)
    if entry is None:
        totals['action_endpoint_out'] += 1
        return
    payload = reps[0].get('payload') or {}
    if payload.get('primitive_id') != entry['id']:
        totals['C17_primitive'] += 1
        return
    exits = []
    status, unjudged = correspondence_content._arg_check(call, payload, exits)
    totals['unjudged_args'] += unjudged
    for exit in exits:
        totals[exit] += 1
    if status == 'failed':
        totals['content_failed'] += 1
    elif unjudged:
        totals['content_unjudged'] += 1
    else:
        totals['content_proven'] += 1


def run(zip_path, ledger_path, delivery_dir, contract_path, out_dir,
        limit=None, progress=None):
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    archive = zipfile.ZipFile(zip_path)
    from .correspondence_source import constant_names
    consts = constant_names(archive.read('script/constant.lua').decode(
        'utf-8', errors='replace'))
    maps = correspondence_data.contract_all_endpoints(contract_path)
    paths = sorted(name for name in archive.namelist()
                   if name.endswith('.lua'))
    totals = collections.Counter()
    samples = []
    done = 0
    for path in paths:
        if limit is not None and done >= limit:
            break
        done += 1
        try:
            raw = archive.read(path)
        except KeyError:
            totals['missing_source_script'] += 1
            continue
        sha = hashlib.sha256(raw).hexdigest()
        mapped = correspondence_map.map_tree(
            raw.decode('utf-8', errors='replace'), consts)
        by_ptr = {call['ptr']: call for call in mapped['calls']}
        totals['scripts'] += 1
        for record in _records(delivery_dir, path):
            ptr = (record.get('evidence') or {}).get('source_ptr')
            totals['records'] += 1
            before = sum(value for name, value in totals.items()
                         if name.startswith('C17_'))
            _check(record, by_ptr.get(ptr), maps, sha, totals)
            after = sum(value for name, value in totals.items()
                        if name.startswith('C17_'))
            if after != before and len(samples) < 50:
                samples.append({'path': path, 'ptr': ptr})
        if progress and done % 2000 == 0:
            progress(f"scripts {done}")
    payload = {'inputs': {'zip': str(zip_path), 'zip_sha256': _file_sha(zip_path),
                          'ledger': str(ledger_path),
                          'ledger_sha256': _file_sha(ledger_path),
                          'delivery': str(delivery_dir),
                          'contract': str(contract_path)},
               'totals': dict(sorted(totals.items())),
               'samples': samples}
    (out / 'summary.json').write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')
    return payload


def main(argv=None):
    parser = argparse.ArgumentParser(description='O-ACTION 记录核验')
    parser.add_argument('--zip', default='D:/software/MDPro3/Data/script.zip')
    parser.add_argument('--ledger',
                        default='script_model/_out/completeness_final/'
                                'node_ledger.jsonl')
    parser.add_argument('--delivery',
                        default='script_model/_out/pool_delivery_full9')
    parser.add_argument('--contract',
                        default='script_model/docs/wire/closure_contract/'
                                'primitive_contract.json')
    parser.add_argument('--out', required=True)
    parser.add_argument('--limit', type=int, default=None)
    args = parser.parse_args(argv)
    summary = run(args.zip, args.ledger, args.delivery, args.contract,
                  args.out, args.limit, progress=print)
    print(json.dumps(summary['totals'], ensure_ascii=False, sort_keys=True))


if __name__ == '__main__':
    main()
