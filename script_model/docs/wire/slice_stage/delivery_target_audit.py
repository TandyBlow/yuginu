# -*- coding: utf-8 -*-
"""delivery_target_audit — deps/target_refs/contract_versions 的独立审计（只读）。

`verify_pool_delivery.py` 检查 deps 定位字段唯一、instance 键在 Ω，但不检查
`primitive_id`/`domain_id` 是否属于冻结合同、`target_refs` 的键集与枚举、
`contract_versions` 的版本值。本片补这三项；不查 target_refs 键的存在性（属 Ω 面）。
"""
import argparse
import collections
import hashlib
import json
import pathlib
import re

ARTIFACTS = {'closure', 'v8_atoms', 'semantics_s1', 'semantics_s2', 'semantics_s3'}
REF_KEYS = {'path', 'artifact', 'key', 'ptr', 'sha256'}
DEP_KINDS = {'instance', 'function_domain', 'primitive'}
HEX64 = re.compile(r'^[0-9a-f]{64}$')


def contract_facts(contract_path):
    data = json.loads(pathlib.Path(contract_path).read_text(encoding='utf-8'))
    ids = {entry['id'] for section in
           ('engine_endpoints', 'lib_domain_functions', 'lib_refs_non_domain',
            'lua_std_primitives') for entry in data.get(section, [])}
    domains = {entry['domain'] for entry in
               data.get('lib_domain_functions', []) if entry.get('domain')}
    return ids, domains


def contract_versions(contract_dir):
    out = {}
    for name, key in (('criteria.json', 'criteria'),
                      ('primitive_contract.json', 'primitives'),
                      ('field_contract.json', 'fields')):
        data = json.loads((pathlib.Path(contract_dir) / name).read_text(
            encoding='utf-8'))
        out[key] = data.get('version')
    return out


def check_record(record, ids, domains, versions, totals, samples):
    cv = record.get('contract_versions') or {}
    for key, expected in versions.items():
        if cv.get(key) != expected:
            totals['fail_version'] += 1
    if not HEX64.match(str(cv.get('roster_sha256') or '')):
        totals['fail_roster_sha'] += 1
    refs = (record.get('evidence') or {}).get('target_refs') or []
    if refs:
        totals['records_with_refs'] += 1
        totals['target_refs'] += len(refs)
    for ref in refs:
        if set(ref) != REF_KEYS:
            totals['fail_ref_keys'] += 1
        if ref.get('artifact') not in ARTIFACTS:
            totals['fail_ref_artifact'] += 1
        if not isinstance(ref.get('path'), str) or not ref.get('key'):
            totals['fail_ref_path_key'] += 1
        if ref.get('ptr') is not None and not isinstance(ref.get('ptr'), str):
            totals['fail_ref_ptr'] += 1
        if ref.get('sha256') is not None and not HEX64.match(
                str(ref.get('sha256'))):
            totals['fail_ref_sha'] += 1
    for dep in record.get('deps') or []:
        totals['deps'] += 1
        kind = dep.get('kind')
        totals['dep_' + str(kind)] += 1
        if kind not in DEP_KINDS:
            totals['fail_dep_kind'] += 1
            continue
        present = [name for name in ('key', 'domain_ref', 'primitive_id')
                   if dep.get(name) is not None]
        if len(present) != 1:
            totals['fail_dep_locator'] += 1
            continue
        if kind == 'primitive' and dep.get('primitive_id') not in ids:
            totals['fail_dep_primitive'] += 1
            if len(samples) < 20:
                samples.append({'id': record.get('id'), 'dep': dep})
        if kind == 'function_domain':
            domain = (dep.get('domain_ref') or {}).get('domain_id')
            if domain not in domains:
                totals['fail_dep_domain'] += 1
                if len(samples) < 20:
                    samples.append({'id': record.get('id'), 'dep': dep})


def run(delivery_dir, contract_path, contract_dir, out_dir):
    ids, domains = contract_facts(contract_path)
    versions = contract_versions(contract_dir)
    totals = collections.Counter()
    samples = []
    digest = hashlib.sha256()
    records = pathlib.Path(delivery_dir) / 'records'
    for target in sorted(records.iterdir()):
        if target.suffix != '.jsonl':
            continue
        blob = target.read_bytes()
        digest.update(blob)
        for raw in blob.splitlines():
            record = json.loads(raw.decode('utf-8'))
            totals['records'] += 1
            check_record(record, ids, domains, versions, totals, samples)
    payload = {'inputs': {'delivery': str(delivery_dir),
                          'contract': str(contract_path),
                          'contract_dir': str(contract_dir),
                          'records_sha256': digest.hexdigest(),
                          'expected_versions': versions,
                          'primitive_ids': len(ids),
                          'domains': sorted(domains)},
               'totals': dict(sorted(totals.items())),
               'samples': samples}
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / 'summary.json').write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')
    return payload


def main(argv=None):
    parser = argparse.ArgumentParser(description='deps/target_refs/版本审计')
    parser.add_argument('--delivery',
                        default='script_model/_out/pool_delivery_full9')
    parser.add_argument('--contract',
                        default='script_model/docs/wire/closure_contract/'
                                'primitive_contract.json')
    parser.add_argument('--contract-dir',
                        default='script_model/docs/wire/closure_contract')
    parser.add_argument('--out', required=True)
    args = parser.parse_args(argv)
    summary = run(args.delivery, args.contract, args.contract_dir, args.out)
    print(json.dumps(summary['totals'], ensure_ascii=False, sort_keys=True))


if __name__ == '__main__':
    main()
