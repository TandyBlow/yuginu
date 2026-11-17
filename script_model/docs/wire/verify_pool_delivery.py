# -*- coding: utf-8 -*-
"""verify_pool_delivery — 全池记录交付的独立核验（零生产导入）。

只读：冻结总账（按 `artifact_manifest.json` 的 SHA 解析）、冻结合同
（`closure_contract/field_contract.json`）、交付目录。只做核验，不重算构造器。

逐卡核验（任一不符即 exit 1）：
1. 记录文件 sha256/字节数/行数与 `manifest.jsonl` 一致；
2. id 全局唯一；每条 id ∈ 该卡总账开放实例；obligation 与实例一致；
3. evidence.source_ptr == 实例 ptr；source_sha256 == 实例源 SHA；
4. representations 非空，kind ∈ 合同 payload_types，payload 顶层键 ⊆ 合同键集，
   artifact ∈ 合同枚举；claim ∈ {translated, not_applicable}；
5. deps 每项按 kind 恰有一个定位字段；instance 型 key 必须落在本卡 Ω，
   或落在公共库 `script/utility.lua` 的 Ω（跨卡依赖只允许指向库域）；
6. contract_versions 四字段齐全且全池唯一；
7. manifest 逐义务计数之和 == 记录数 == 该卡总账权威开放实例的认领数。
"""
import hashlib
import json
import pathlib
import sys

import verify_pool_delivery_io as io

CONTRACT = pathlib.Path(__file__).resolve().parent / 'closure_contract'
ARTIFACTS = {'closure', 'v8_atoms', 'semantics_s1', 'semantics_s2',
             'semantics_s3'}


def _check_record(record, index, kinds, allowed, versions_seen, failures,
                  library_ids, specs=None):
    rid = record.get('id')
    failures_here = []
    if rid not in index:
        failures.append(f'{rid}: not an open ledger instance')
        return 0
    ptr, sha, obligation = index[rid]
    if record.get('obligation') != obligation:
        failures.append(f'{rid}: obligation {record.get("obligation")} != '
                        f'{obligation}')
    if record.get('claim') not in ('translated', 'not_applicable'):
        failures.append(f'{rid}: bad claim')
    evidence = record.get('evidence') or {}
    if evidence.get('source_ptr') != ptr:
        failures.append(f'{rid}: evidence.source_ptr != ledger ptr')
    if evidence.get('source_sha256') != sha:
        failures.append(f'{rid}: evidence.source_sha256 != ledger sha')
    reps = record.get('representations') or []
    if not reps:
        failures.append(f'{rid}: no representation')
    for rep in reps:
        kind = rep.get('kind')
        if kind not in kinds:
            failures.append(f'{rid}: unknown kind {kind}')
            continue
        if rep.get('artifact') not in ARTIFACTS:
            failures.append(f'{rid}: bad artifact')
        extra = set(rep.get('payload') or {}) - allowed[kind]
        if extra:
            failures_here.append(f'{rid}: {kind} extra keys '
                                 f'{sorted(extra)[:3]}')
        if specs:
            from verify_pool_delivery_types import payload_type_errors
            for problem in payload_type_errors(
                    kind, rep.get('payload') or {}, specs):
                failures_here.append(f'{rid}: {kind} {problem}')
    for dep in record.get('deps') or []:
        present = [k for k in ('key', 'domain_ref', 'primitive_id')
                   if dep.get(k) is not None]
        if len(present) != 1:
            failures.append(f'{rid}: dep locator {present}')
            continue
        key = dep.get('key')
        if dep.get('kind') == 'instance' and key:
            if key in index or key in library_ids:
                continue
            failures.append(f'{rid}: dep key outside card/library omega')
    versions = record.get('contract_versions') or {}
    if set(versions) != {'criteria', 'primitives', 'fields', 'roster_sha256'}:
        failures.append(f'{rid}: contract_versions keys')
    else:
        versions_seen.add(json.dumps(versions, sort_keys=True))
    failures.extend(failures_here[:1])
    return 1


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    delivery = pathlib.Path(argv[0] if argv else '.')
    contract = json.loads((CONTRACT / 'field_contract.json')
                          .read_text('utf-8'))
    kinds = set(contract['payload_types'])
    specs = dict(contract['payload_types'])
    allowed = {kind: io.payload_keys(spec)
               for kind, spec in contract['payload_types'].items()}
    cards = {}
    with (delivery / 'manifest.jsonl').open(encoding='utf-8') as stream:
        for line in stream:
            row = json.loads(line)
            cards[row['path']] = row
    failures, seen, versions_seen = [], {}, set()
    totals = {'cards': 0, 'records': 0}
    library_ids = set()
    for path, rows in io.ledger_groups(io.resolve_ledger()):
        index = io.omega_of(rows)
        if path == io.UBIQUITY:
            library_ids = set(index)
        if path not in cards:
            continue
        totals['cards'] += 1
        row = cards[path]
        target = delivery / 'records' / (path.replace('script/', '')
                                         .replace('/', '__') + '.jsonl')
        blob = target.read_bytes() if target.exists() else b''
        if hashlib.sha256(blob).hexdigest() != row['sha256']:
            failures.append(f'{path}: sha256 mismatch')
            continue
        if len(blob) != row['bytes']:
            failures.append(f'{path}: bytes mismatch')
        lines = blob.decode('utf-8').splitlines() if blob else []
        if len(lines) != row['records']:
            failures.append(f'{path}: {len(lines)} lines != manifest '
                            f"{row['records']}")
        claimed = 0
        for line in lines:
            record = json.loads(line)
            if record['id'] in seen:
                failures.append(f"{path}: duplicate id {record['id']}")
            seen[record['id']] = path
            claimed += _check_record(record, index, kinds, allowed,
                                     versions_seen, failures, library_ids,
                                     specs)
        totals['records'] += claimed
        if claimed != sum(row['by_family'].values()):
            failures.append(f'{path}: by_family sum mismatch')
        if claimed != row['records']:
            failures.append(f'{path}: records != by_family sum')
    summary = json.loads((delivery / 'summary.json').read_text('utf-8'))
    if summary['cards'] != len(cards):
        failures.append('summary.cards != manifest rows')
    if summary['totals']['records'] != totals['records']:
        failures.append('summary.records != verified records')
    if len(versions_seen) > 1:
        failures.append(f'contract_versions not uniform: {len(versions_seen)}')
    print(f"delivery: cards={len(cards)} records={totals['records']} "
          f'versions={len(versions_seen)}')
    for item in failures[:20]:
        print('FAIL', item)
    print(f'failures={failures[:2] if failures else "none"} '
          f'count={len(failures)}')
    return 1 if failures else 0


if __name__ == '__main__':
    sys.exit(main())
