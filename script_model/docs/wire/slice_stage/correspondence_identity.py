# -*- coding: utf-8 -*-
"""correspondence_identity — 全池 O-IDENT 的本地绑定规则核验。

只判两类规则（语义可由源码独立确定）：
- `IR-LOCAL-CREATE`：接收者是本地创建/克隆的 Effect；chain 必须是
  `[唯一可见创建值指针, 调用指针]`，且该值来自 `Effect.CreateEffect` 或 `x:Clone()`；
- `IR-LOCAL-QUERY`：接收者是本地查询结果；chain 必须是 `[唯一可见赋值值指针, 调用指针]`。

其它 rule_id（参数/别名/库命名空间等）需要未定裁定或跨脚本解析，本片如实不判。
"""
import argparse
import collections
import hashlib
import json
import pathlib
import zipfile

from . import correspondence_map
from . import correspondence_binding as binding
from .correspondence_decl_check import _rhs_kind

_MARKS = (b'"obligation": "O-IDENT"', b'"obligation":"O-IDENT"')
LOCAL_RULES = ('IR-LOCAL-CREATE', 'IR-LOCAL-QUERY')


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


def _check(record, call, defs, by_ptr, sha, totals):
    reps = record.get('representations') or []
    if len(reps) != 1 or reps[0].get('kind') != 'identity_proof':
        totals['C14_representation'] += 1
        return
    if (record.get('evidence') or {}).get('source_sha256') != sha:
        totals['C14_sha_mismatch'] += 1
        return
    payload = reps[0].get('payload') or {}
    rule = payload.get('rule_id')
    if rule not in LOCAL_RULES:
        totals['rule_out:' + str(rule)] += 1
        return
    totals['local_records'] += 1
    chain = payload.get('chain') or []
    if len(chain) != 2 or chain[-1] != call['ptr']:
        totals['C14_chain_shape'] += 1
        return
    if call.get('receiver_kind') != 'name' or not call.get('receiver'):
        totals['receiver_shape'] += 1
        return
    item, reason = binding.unique_binding(
        defs, call['function'], call['receiver'], call['ptr'])
    if item is None:
        totals['binding_' + reason] += 1
        return
    if rule == 'IR-LOCAL-CREATE' and _rhs_kind(item['value_ptr'], by_ptr) is None:
        totals['binding_rhs_unsupported'] += 1
        return
    if chain[0] != item['value_ptr']:
        totals['C14_chain_mismatch'] += 1
        return
    totals['proven'] += 1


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
        for record in _records(delivery_dir, path):
            call = by_ptr.get((record.get('evidence') or {}).get('source_ptr'))
            if call is None:
                totals['identity_ptr_not_call'] += 1
                continue
            totals['records'] += 1
            before = (totals['C14_chain_mismatch'], totals['C14_chain_shape'])
            _check(record, call, defs, by_ptr, sha, totals)
            if (totals['C14_chain_mismatch'], totals['C14_chain_shape']) != before:
                bad_scripts.add(path)
                if len(samples) < 50:
                    samples.append({'path': path, 'ptr': call['ptr'],
                                    'rule': ((record.get('representations') or
                                              [{}])[0].get('payload') or {})
                                    .get('rule_id')})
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
    parser = argparse.ArgumentParser(description='O-IDENT 本地规则核验')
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
