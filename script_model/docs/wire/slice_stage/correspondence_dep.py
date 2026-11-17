# -*- coding: utf-8 -*-
"""correspondence_dep — 全池合同终点的 O-DEP 内容核验（切片 S 的 C8 扩到全池）。

对每个终点属于冻结合同 35 条的调用（20 个冒号 + 15 个点号写法）：
1. 账本行是否欠 `O-DEP`（不欠则如实记未判）；
2. 欠则交付该指针上恰 1 条 `O-DEP`，记录身份与脚本摘要一致；
3. 目标：引擎终点 `primitive_id`，库函数域 `domain_id`（别名按库源码解析）；
4. 实参：数目/槽号/指针/种类/字面量（判定见 `correspondence_dep_check`）。
"""
import argparse
import collections
import hashlib
import json
import pathlib
import re
import zipfile

from . import (correspondence_data, correspondence_dep_check as check,
               correspondence_map)

_PATH_RE = re.compile(rb'"path":\s*"([^"]+)"')
_ALIAS_RE = re.compile(r'^(\w+)\s*=\s*(\w+)\s*$', re.M)


def _file_sha(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest()


def run(zip_path, ledger_path, delivery_dir, contract_path, out_dir,
        limit=None, progress=None):
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    archive = zipfile.ZipFile(zip_path)
    from .correspondence_source import constant_names
    consts = constant_names(archive.read('script/constant.lua').decode(
        'utf-8', errors='replace'))
    aliases = dict(_ALIAS_RE.findall(
        archive.read('script/utility.lua').decode('utf-8', errors='replace')))
    maps = correspondence_data.contract_all_endpoints(contract_path, aliases)
    totals = collections.Counter()
    samples = []
    state = {'path': None, 'rows': [], 'scripts': 0}

    def flush():
        path, rows = state['path'], state['rows']
        state['rows'] = []
        if path is None:
            return
        if limit is not None and state['scripts'] >= limit:
            return
        state['scripts'] += 1
        try:
            raw = archive.read(path)
        except KeyError:
            totals['missing_source_script'] += 1
            return
        sha = hashlib.sha256(raw).hexdigest()
        mapped = correspondence_map.map_tree(
            raw.decode('utf-8', errors='replace'), consts)
        calls = []
        for call in mapped['calls']:
            entry = check.endpoint_id(call, maps)
            if entry:
                call['endpoint_entry'] = entry
                calls.append(call)
        totals['scripts'] += 1
        totals['target_calls'] += len(calls)
        if not calls:
            return
        owed_ptrs = {row['ptr'] for row in rows
                     if 'O-DEP' in (row.get('obligations') or [])}
        records = check.dep_records(delivery_dir, path)
        by_ptr = collections.Counter(
            (rec.get('evidence') or {}).get('source_ptr') for rec in records)
        call_ptrs = {call['ptr'] for call in calls}
        for call in calls:
            check.check_call(call, call['endpoint_entry'],
                             call['ptr'] in owed_ptrs, records, totals, sha)
        for ptr, count in by_ptr.items():
            if ptr not in call_ptrs:
                totals['dep_record_outside_endpoint_map'] += count
                if len(samples) < 50:
                    samples.append({'kind': 'outside', 'path': path,
                                    'ptr': ptr})
        if progress and totals['scripts'] % 500 == 0:
            progress(f"scripts {totals['scripts']}")

    digest = hashlib.sha256()
    lines = 0
    with open(ledger_path, 'rb') as stream:
        for raw in stream:
            digest.update(raw)
            lines += 1
            match = _PATH_RE.search(raw)
            if match is None:
                continue
            path = match.group(1).decode('utf-8')
            if path != state['path']:
                flush()
                state['path'] = path
            state['rows'].append(json.loads(raw.decode('utf-8')))
    flush()
    payload = {'inputs': {'zip': str(zip_path), 'zip_sha256': _file_sha(zip_path),
                          'ledger': str(ledger_path),
                          'ledger_sha256': digest.hexdigest(),
                          'ledger_lines': lines,
                          'delivery': str(delivery_dir),
                          'contract': str(contract_path)},
               'endpoints': sum(len(table) for table in maps.values()),
               'endpoint_shapes': {name: len(table)
                                   for name, table in maps.items()},
               'aliases': aliases,
               'totals': dict(sorted(totals.items())),
               'samples': samples}
    (out / 'summary.json').write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')
    return payload


def main(argv=None):
    parser = argparse.ArgumentParser(description='全池 O-DEP 内容核验')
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
