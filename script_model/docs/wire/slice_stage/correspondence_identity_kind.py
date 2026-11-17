# -*- coding: utf-8 -*-
"""correspondence_identity_kind — O-IDENT `recv_kind` 的**可证子集**核验。

只有四类接收者种类能从源码/冻结合同直接推出：
- `IR-LOCAL-CREATE` → `Effect`（绑定右值是 `Effect.CreateEffect` 或 `x:Clone()`）；
- `IR-ALIAS` → `Param`（接收者是函数形参）；
- `IR-LIB-NS` → `EngineNS`/`Auxiliary`（全局命名空间调用）；
- `IR-LIB-TABLE` → `Table`（库表点号调用）。
其余（`Card`/`Effect`/`Group` 的运行时对象种类、`IR-PARAM-*`、`IR-CHAIN-RECV`）
需要 ABI 参数类型/返回角色，未判。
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
LIB_KINDS = {'IR-LIB-NS': {'EngineNS', 'Auxiliary'}, 'IR-LIB-TABLE': {'Table'}}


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


def _global(call, params, defs):
    if call.get('receiver_kind') != 'name':
        return False
    if call.get('receiver') in (params.get(call['function']) or []):
        return False
    item, reason = binding.unique_binding(
        defs, call['function'], call.get('receiver'), call['ptr'])
    return item is None and reason == 'none'


def _check(record, call, params, defs, by_ptr, totals):
    reps = record.get('representations') or []
    if len(reps) != 1 or reps[0].get('kind') != 'identity_proof':
        totals['C21_representation'] += 1
        return
    payload = reps[0].get('payload') or {}
    rule = payload.get('rule_id')
    kind = payload.get('recv_kind')
    if rule == 'IR-LOCAL-CREATE':
        item, reason = binding.unique_binding(
            defs, call['function'], call.get('receiver'), call['ptr'])
        if item is None:
            totals['binding_' + reason] += 1
            totals['kind_unjudged'] += 1
            return
        if _rhs_kind(item['value_ptr'], by_ptr) is None:
            totals['binding_rhs_unsupported'] += 1
            totals['kind_unjudged'] += 1
            return
        if kind != 'Effect':
            totals['C21_kind'] += 1
            return
    elif rule == 'IR-ALIAS':
        if call.get('receiver_kind') != 'name' or \
                call.get('receiver') not in (params.get(call['function']) or []):
            totals['kind_unjudged'] += 1
            return
        if kind != 'Param':
            totals['C21_kind'] += 1
            return
    elif rule in LIB_KINDS:
        bare_ns = rule == 'IR-LIB-NS' and call['shape'] == 'name_call'
        if not bare_ns and not _global(call, params, defs):
            totals['kind_unjudged'] += 1
            return
        if kind not in LIB_KINDS[rule]:
            totals['C21_kind'] += 1
            return
    else:
        totals['kind_unjudged'] += 1
        return
    totals['kind_proven'] += 1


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
    done = 0
    for path in paths:
        if limit is not None and done >= limit:
            break
        done += 1
        try:
            mapped = correspondence_map.map_tree(
                archive.read(path).decode('utf-8', errors='replace'), consts)
        except KeyError:
            totals['missing_source_script'] += 1
            continue
        by_ptr = {call['ptr']: call for call in mapped['calls']}
        defs = collections.defaultdict(list)
        for item in mapped['locals'] + mapped['assigns']:
            defs[(item['function'], item['name'])].append(item)
        totals['scripts'] += 1
        for record in _records(delivery_dir, path):
            ptr = (record.get('evidence') or {}).get('source_ptr')
            call = by_ptr.get(ptr)
            if call is None:
                totals['identity_ptr_not_call'] += 1
                continue
            totals['records'] += 1
            before = sum(value for name, value in totals.items()
                         if name.startswith('C21_'))
            _check(record, call, mapped['functions'], defs, by_ptr, totals)
            after = sum(value for name, value in totals.items()
                        if name.startswith('C21_'))
            if after != before and len(samples) < 50:
                samples.append({'path': path, 'ptr': ptr})
        if progress and done % 2000 == 0:
            progress(f"scripts {done}")
    payload = {'inputs': {'zip': str(zip_path), 'zip_sha256': _file_sha(zip_path),
                          'ledger': str(ledger_path),
                          'ledger_sha256': _file_sha(ledger_path),
                          'delivery': str(delivery_dir)},
               'totals': dict(sorted(totals.items())),
               'samples': samples}
    (out / 'summary.json').write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')
    return payload


def main(argv=None):
    parser = argparse.ArgumentParser(description='O-IDENT recv_kind 可证子集核验')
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
