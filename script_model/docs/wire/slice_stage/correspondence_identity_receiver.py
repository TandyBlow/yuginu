# -*- coding: utf-8 -*-
"""correspondence_identity_receiver — O-IDENT 规则名 vs 源码接收者形态。

只判**语法形态**与规则名是否相符（不判 `recv_kind` 的运行时对象种类）：
- `IR-PARAM-SELF`／`IR-PARAM-HANDLER`／`IR-ALIAS`：冒号调用，接收者是本函数形参；
- `IR-LOCAL-CREATE`／`IR-LOCAL-QUERY`：冒号调用，接收者在调用点有可见局部绑定；
- `IR-CHAIN-RECV`：冒号调用，接收者是调用/方法调用的结果；
- `IR-LIB-NS`：裸名调用（`getmetatable`/`ipairs`）；
- `IR-LIB-TABLE`：点号调用，接收者不是形参/局部（库表）。
表外规则如实未判。
"""
import argparse
import collections
import hashlib
import json
import pathlib
import zipfile

from . import correspondence_map
from . import correspondence_binding as binding

_MARKS = (b'"obligation": "O-IDENT"', b'"obligation":"O-IDENT"')
PARAM_RULES = ('IR-PARAM-SELF', 'IR-PARAM-HANDLER', 'IR-ALIAS')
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


def _local_state(call, defs):
    """→ 'unique' / 'ambiguous' / 'none'。"""
    item, reason = binding.unique_binding(
        defs, call['function'], call.get('receiver'), call['ptr'])
    if item is not None:
        return 'unique'
    return 'ambiguous' if reason in ('ambiguous', 'position') else 'none'


def _check(record, call, params, defs, totals):
    reps = record.get('representations') or []
    if len(reps) != 1 or reps[0].get('kind') != 'identity_proof':
        totals['C20_representation'] += 1
        return
    payload = reps[0].get('payload') or {}
    rule = payload.get('rule_id')
    if rule in PARAM_RULES:
        function_params = params.get(call['function']) or []
        if call.get('receiver_kind') != 'name':
            totals['C20_receiver_form'] += 1
            return
        if call.get('receiver') not in function_params:
            totals['C20_receiver_param'] += 1
            return
    elif rule in LOCAL_RULES:
        if call.get('receiver_kind') != 'name':
            totals['C20_receiver_form'] += 1
            return
        state = _local_state(call, defs)
        if state == 'ambiguous':
            totals['receiver_ambiguous'] += 1
            return
        if state == 'none':
            totals['C20_receiver_local'] += 1
            return
    elif rule == 'IR-CHAIN-RECV':
        if call.get('receiver_kind') not in ('invoke', 'call'):
            totals['C20_receiver_form'] += 1
            return
    elif rule == 'IR-LIB-NS':
        if call['shape'] == 'name_call':
            totals['receiver_proven'] += 1
            return
        if call['shape'] != 'field_call' or call.get('receiver_kind') != 'name':
            totals['C20_receiver_form'] += 1
            return
    elif rule == 'IR-LIB-TABLE':
        if call.get('receiver_kind') != 'name':
            totals['C20_receiver_form'] += 1
            return
        receiver = call.get('receiver')
        if receiver in (params.get(call['function']) or []):
            totals['lib_local_receiver'] += 1
            return
        state = _local_state(call, defs)
        if state != 'none':
            totals['receiver_ambiguous' if state == 'ambiguous'
                   else 'lib_local_receiver'] += 1
            return
    else:
        totals['rule_out'] += 1
        return
    totals['receiver_proven'] += 1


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
                         if name.startswith('C20_'))
            _check(record, call, mapped['functions'], defs, totals)
            after = sum(value for name, value in totals.items()
                        if name.startswith('C20_'))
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
    parser = argparse.ArgumentParser(description='O-IDENT 接收者形态核验')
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
