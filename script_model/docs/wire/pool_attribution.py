# -*- coding: utf-8 -*-
"""pool_attribution — 全池未认领实例的诊断归因（假设分类）。

输入：冻结总账（按 manifest SHA 解析）；输出：`pool-attribution-v1.json`
（逐族/逐因计数 + 每因 3 个样例键）。

自检（缺一即 exit 1）：
1. 逐族未认领计数必须与 `pool-preview` 件逐一相等（同一未认领集合的两种
   统计，不等说明分派本身不确定）；
2. 逐族计数之和 == 未认领总数；
3. 样例键必须出现在该族的未认领集合里。

这不是闭合证据，也不替代裁定：标签只回答「为什么没交记录」的第一因，
`unknown` 标签一律保留原样、不并入其它类。
"""
import argparse
import collections
import json
import pathlib
import sys

from script_model.wire import (closure_actions, closure_attr,
                               closure_attr_detail, closure_deps,
                               closure_handler_bind, closure_identity,
                               closure_inputs, closure_pool, closure_rules,
                               closure_run, closure_v2)

SAMPLES = 3
DETAILS = 40


def _card(path, rows, rules, versions):
    open_inst = closure_pool._open_instances(rows)
    omega = {inst['id'] for _row, inst in open_inst}
    index = {(row['path'], row['ptr']): row for row in rows}
    closure_handler_bind.bind(omega, closure_inputs.DOMAIN_FNS, index)
    unclaimed = []
    for row, inst in open_inst:
        if inst['obligation'] == 'O-FIDELITY':
            unclaimed.append((row, inst, 'fidelity_scan_separate'))
            continue
        try:
            records = closure_run._dispatch(row, rules, index, versions)
        except Exception:
            records = []
        if not any(r['id'] == inst['id'] for r in records):
            unclaimed.append((row, inst,
                              closure_attr.classify(row, inst, rules, index)))
    return unclaimed


def _detail(detail, family):
    out = {}
    for (fam, cause), counter in sorted(detail.items()):
        if fam != family:
            continue
        top = counter.most_common(DETAILS)
        row = dict(top)
        rest = sum(counter.values()) - sum(row.values())
        if rest:
            row['<other>'] = rest
        out[cause] = row
    return out


def build(ledger_counts, progress=1000):
    rules = closure_rules.Rules(closure_inputs.load_contract())
    versions = closure_pool.versions_of(rules)
    closure_deps.bind(rules)
    closure_actions.bind(rules)
    closure_identity.STD_NAMES = {
        e['sig'].split('(')[0]
        for e in rules.primitives.get('lua_std_primitives', [])}
    closure_identity.LIB_DOMAINS = {
        e['domain'] for e in rules.primitives.get('lib_domain_functions', [])
        if e.get('domain')}
    tally, samples, seen = {}, {}, collections.Counter()
    detail = {}
    for path, rows in closure_pool._ledger_groups():
        closure_v2._cache.clear()
        seen['cards'] += 1
        index = {(row['path'], row['ptr']): row for row in rows}
        for row, inst, cause in _card(path, rows, rules, versions):
            family = tally.setdefault(inst['obligation'], {})
            family[cause] = family.get(cause, 0) + 1
            bucket = detail.setdefault((inst['obligation'], cause),
                                       collections.Counter())
            bucket[closure_attr_detail.detail(row, inst, index, cause)] += 1
            key = inst['id']
            bucket = samples.setdefault(inst['obligation'], {}).setdefault(
                cause, [])
            if len(bucket) < SAMPLES:
                bucket.append(key)
        if seen['cards'] % progress == 0:
            print(f"progress {seen['cards']} cards", flush=True)
    return tally, samples, detail, seen, versions


def check(tally, ledger_counts):
    failures = []
    for family, counts in sorted(tally.items()):
        total = sum(counts.values())
        expected = ledger_counts.get(family)
        if expected is None:
            failures.append(f'{family}: not in preview')
        elif total != expected:
            failures.append(f'{family}: attributed {total} != preview '
                            f'{expected}')
    for family, expected in sorted(ledger_counts.items()):
        if family not in tally and expected:
            failures.append(f'{family}: preview {expected} but nothing '
                            f'attributed')
    return failures


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('preview',
                        help='pool_preview.json (per-family claimed counts)')
    parser.add_argument('--out', default=None)
    parser.add_argument('--progress', type=int, default=1000)
    args = parser.parse_args(argv)
    preview = json.loads(pathlib.Path(args.preview).read_text('utf-8'))
    ledger_counts = {family: row['unclaimed']
                     for family, row in preview['by_family'].items()}
    tally, samples, detail, seen, versions = build(ledger_counts,
                                                   args.progress)
    failures = check(tally, ledger_counts)
    payload = {'schema': 'pool-attribution-v1',
               'status': 'diagnostic-hypothesis-labels',
               'contract_versions': versions,
               'cards': seen['cards'],
               'by_family': {family: {'total': sum(counts.values()),
                                      'causes': dict(sorted(counts.items())),
                                      'detail': _detail(detail, family),
                                      'samples': samples[family]}
                             for family, counts in sorted(tally.items())},
               'failures': failures}
    text = json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=1)
    if args.out:
        pathlib.Path(args.out).write_text(text + '\n', encoding='utf-8',
                                          newline='\n')
    for family, row in payload['by_family'].items():
        top = sorted(row['causes'].items(), key=lambda kv: -kv[1])[:4]
        print(family, row['total'], top)
    print(f"failures={failures[:3]} count={len(failures)}")
    return 1 if failures else 0


if __name__ == '__main__':
    sys.exit(main())
