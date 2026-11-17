# -*- coding: utf-8 -*-
"""payload_type_attribution — 52,371 处字段类型违规的**归因统计**（不修任何记录）。

三类违规逐条计数并归因：
- `decl_slot.effect_binding` 为 null → 按源码重建「为何生产端不绑定」；
- `identity_proof.recv_kind` 不在冻结合同枚举内 → 按 rule_id 计；
- `limit_slot.code_expr` 为 null → 计数。

`effect_binding` 的成因分类只复刻生产端 `closure_v2.creation_ptr` 的可见规则
（顶层 `local v=Effect.CreateEffect(...)`），分类口径见 `_cause`。
"""
import argparse
import collections
import json
import pathlib
import re
import zipfile

from . import correspondence_map
from .correspondence_source import constant_names

ENUM = {'Card', 'Effect', 'Group', 'Auxiliary', 'Table', 'EngineNS',
        'Player', 'Int'}
TOP_STMT = re.compile(r'^/functions/[^/]+/body/body/\d+$')


def _scan(records_dir, totals, by_rule, by_role_arg, nulls):
    for target in sorted(pathlib.Path(records_dir).iterdir()):
        if target.suffix != '.jsonl':
            continue
        totals['files'] += 1
        with target.open(encoding='utf-8') as stream:
            for line in stream:
                record = json.loads(line)
                totals['records'] += 1
                for rep in record.get('representations') or []:
                    kind = rep.get('kind')
                    payload = rep.get('payload') or {}
                    if kind == 'decl_slot':
                        if payload.get('effect_binding') is None:
                            totals['decl_effect_binding_null'] += 1
                            arg = payload.get('arg') or {}
                            by_role_arg[(payload.get('role'),
                                         arg.get('value_kind'))] += 1
                            ident = rep.get('identity') or {}
                            nulls[ident.get('path')].append(
                                (record['evidence']['source_ptr'],
                                 ident.get('function')))
                        arg = payload.get('arg') or {}
                        if arg.get('value_kind') in ('const_ref', 'name',
                                                     'expr') \
                                and not isinstance(arg.get('parent_struct'),
                                                   dict):
                            totals['decl_parent_struct_missing'] += 1
                    elif kind == 'identity_proof':
                        value = payload.get('recv_kind')
                        if value not in ENUM:
                            totals['ident_recv_kind_outside_enum'] += 1
                            by_rule[(payload.get('rule_id'), value)] += 1
                    elif kind == 'limit_slot':
                        if payload.get('code_expr') is None:
                            totals['limit_code_expr_null'] += 1


def _cause(call, calls, locals_, assigns_, function):
    if call is None:
        return 'unjoined_site'
    if call.get('receiver_kind') != 'name':
        return 'non_lexical_receiver'
    name = call.get('receiver')
    local = [x for x in locals_
             if x['function'] == function and x['name'] == name]
    create_top = create_nested = clone = other = False
    for entry in local:
        method = (calls.get(entry['value_ptr']) or {}).get('method')
        if method == 'CreateEffect':
            if TOP_STMT.match(entry['stmt_ptr']):
                create_top = True
            else:
                create_nested = True
        elif method == 'Clone':
            clone = True
        else:
            other = True
    if create_top:
        return 'top_create_would_bind'
    if create_nested:
        return 'nested_create'
    if clone:
        return 'clone_creation'
    if local or [a for a in assigns_
                 if a['function'] == function and a['name'] == name]:
        return 'local_assignment_other' if local else 'non_local_assignment'
    return 'no_assignment_in_function'


def _split(nulls, zip_path, totals, samples):
    archive = zipfile.ZipFile(zip_path)
    consts = constant_names(archive.read('script/constant.lua').decode(
        'utf-8', errors='replace'))
    for path in sorted(nulls):
        mapped = correspondence_map.map_tree(
            archive.read(path).decode('utf-8', errors='replace'), consts)
        calls = {c['ptr']: c for c in mapped['calls']}
        for ptr, function in nulls[path]:
            call = calls.get(ptr)
            cause = _cause(call, calls, mapped['locals'],
                           mapped['assigns'], function)
            totals['decl_binding_' + cause] += 1
            if len(samples[cause]) < 3:
                samples[cause].append({
                    'path': path, 'ptr': ptr, 'function': function,
                    'receiver': (call or {}).get('receiver'),
                    'method': (call or {}).get('method')})


def run(delivery_dir, zip_path, out_dir):
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    totals = collections.Counter()
    by_rule = collections.Counter()
    by_role_arg = collections.Counter()
    nulls = collections.defaultdict(list)
    _scan(pathlib.Path(delivery_dir) / 'records', totals, by_rule,
          by_role_arg, nulls)
    samples = collections.defaultdict(list)
    _split(nulls, zip_path, totals, samples)
    payload = {'inputs': {'delivery': str(delivery_dir), 'zip': str(zip_path)},
               'totals': dict(sorted(totals.items())),
               'by_rule': {f'{rule}|{value}': count for (rule, value), count
                           in sorted(by_rule.items())},
               'by_role_arg': {f'{role}|{value}': count for (role, value),
                               count in sorted(by_role_arg.items(),
                                               key=lambda item: -item[1])},
               'samples': dict(samples)}
    (out / 'summary.json').write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')
    return payload


def main(argv=None):
    parser = argparse.ArgumentParser(description='字段类型违规归因统计')
    parser.add_argument('--delivery',
                        default='script_model/_out/pool_delivery_full9')
    parser.add_argument('--zip', default='D:/software/MDPro3/Data/script.zip')
    parser.add_argument('--out', required=True)
    args = parser.parse_args(argv)
    summary = run(args.delivery, args.zip, args.out)
    print(json.dumps(summary['totals'], ensure_ascii=False, sort_keys=True))


if __name__ == '__main__':
    main()
