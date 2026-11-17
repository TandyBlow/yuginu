# -*- coding: utf-8 -*-
"""correspondence_lifecycle — 全池 O-REG 生命周期记录核验。

对每条唯一的 `(registration.call_ptr, creation.call_ptr)`：
1. 注册调用必须是 `RegisterEffect`（冒号或 `Duel.RegisterEffect`），`arg_ptr` 正确；
2. `runtime_context.owner` == 源码实参名；
3. 该名字在注册点有**词法唯一可见**的绑定，且 `creation.call_ptr` 等于该绑定值，
   右值是 `Effect.CreateEffect` 或 `x:Clone()`；
4. `creation.source_candidates` 的 used 项包含 `creation.call_ptr`；
5. `assembly` 每个键都必须指向同函数、同接收者、`Set*` 方法的真实调用
   （一方向检查；完整性不作判据，见文件末说明）。
"""
import argparse
import collections
import hashlib
import json
import pathlib
import zipfile

from . import correspondence_map
from .correspondence_lifecycle_check import _check

_MARKS = (b'"obligation": "O-REG"', b'"obligation":"O-REG"')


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


def run(zip_path, ledger_path, delivery_dir, out_dir, limit=None,
        progress=None):
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    archive = zipfile.ZipFile(zip_path)
    from .correspondence_source import constant_names
    consts = constant_names(archive.read('script/constant.lua').decode(
        'utf-8', errors='replace'))
    paths = sorted(name for name in archive.namelist()
                   if name.endswith('.lua'))
    totals = collections.Counter()
    samples = []
    bad_scripts = set()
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
        defs = collections.defaultdict(list)
        for item in mapped['locals'] + mapped['assigns']:
            defs[(item['function'], item['name'])].append(item)
        totals['scripts'] += 1
        seen = set()
        for record in _records(delivery_dir, path):
            payload = ((record.get('representations') or [{}])[0]
                       .get('payload') or {})
            reg = payload.get('registration') or {}
            creation = payload.get('creation') or {}
            key = (reg.get('call_ptr'), creation.get('call_ptr'))
            if key in seen:
                totals['duplicate_records'] += 1
                continue
            seen.add(key)
            totals['lifecycles'] += 1
            call = by_ptr.get(reg.get('call_ptr'))
            before = sum(value for name, value in totals.items()
                         if name.startswith('C15_'))
            _check(record, call, path, defs, by_ptr, sha, totals)
            after = sum(value for name, value in totals.items()
                        if name.startswith('C15_'))
            if after != before:
                bad_scripts.add(path)
                if len(samples) < 50:
                    samples.append({'path': path,
                                    'registration': reg.get('call_ptr'),
                                    'creation': creation.get('call_ptr')})
        if progress and done % 2000 == 0:
            progress(f"scripts {done}")
    payload = {'inputs': {'zip': str(zip_path), 'zip_sha256': _file_sha(zip_path),
                          'ledger': str(ledger_path),
                          'ledger_sha256': _file_sha(ledger_path),
                          'delivery': str(delivery_dir)},
               'totals': dict(sorted(totals.items())),
               'scripts_with_failure': len(bad_scripts),
               'samples': samples}
    (out / 'summary.json').write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')
    return payload


def main(argv=None):
    parser = argparse.ArgumentParser(description='O-REG 生命周期核验')
    parser.add_argument('--zip', default='D:/software/MDPro3/Data/script.zip')
    parser.add_argument('--ledger',
                        default='script_model/_out/completeness_final/'
                                'node_ledger.jsonl')
    parser.add_argument('--delivery',
                        default='script_model/_out/pool_delivery_full9')
    parser.add_argument('--out', required=True)
    parser.add_argument('--limit', type=int, default=None)
    args = parser.parse_args(argv)
    summary = run(args.zip, args.ledger, args.delivery, args.out, args.limit,
                  progress=print)
    print(json.dumps(summary['totals'], ensure_ascii=False, sort_keys=True))


if __name__ == '__main__':
    main()
