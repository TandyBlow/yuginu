# -*- coding: utf-8 -*-
"""struct_child_keys_audit — struct_slot.child_keys 与 V2 schema 字段集对账（只读）。

V2 schema 为每种节点列出 `required` 字段。`child_keys` 应至少包含这些字段
（去掉 node/span/unexplained/rt_det 元数据）；本片逐 struct_slot 记录核对
「required ⊆ child_keys」，并统计 child_keys 中不在 schema 字段集的键。
"""
import argparse
import collections
import json
import pathlib

META = {'node', 'span', 'unexplained', 'rt_det'}


def schema_facts(schema_path):
    data = json.loads(pathlib.Path(schema_path).read_text(encoding='utf-8'))
    out = {}
    for name, spec in (data.get('$defs') or {}).items():
        if not isinstance(spec, dict):
            continue
        properties = set((spec.get('properties') or {}).keys())
        required = set(spec.get('required') or [])
        if properties and required:
            out[name] = (required - META, properties - META)
    return out


def run(delivery_dir, schema_path, out_dir):
    facts = schema_facts(schema_path)
    totals = collections.Counter()
    by_kind = collections.Counter()
    missing_fields = collections.Counter()
    extra_fields = collections.Counter()
    samples = []
    records = pathlib.Path(delivery_dir) / 'records'
    for item in sorted(records.iterdir()):
        if item.suffix != '.jsonl':
            continue
        with item.open(encoding='utf-8') as stream:
            for line in stream:
                record = json.loads(line)
                for rep in record.get('representations') or []:
                    if rep.get('kind') != 'struct_slot':
                        continue
                    payload = rep.get('payload') or {}
                    kind = payload.get('node_kind')
                    if kind not in facts:
                        continue
                    totals['rows'] += 1
                    keys = set(payload.get('child_keys') or [])
                    required, properties = facts[kind]
                    missing = required - keys
                    extra = keys - properties
                    if missing:
                        by_kind[kind] += 1
                        for name in missing:
                            missing_fields[name] += 1
                        if len(samples) < 20:
                            samples.append({'id': record.get('id'),
                                            'kind': kind,
                                            'keys': sorted(keys),
                                            'missing': sorted(missing)})
                    if extra:
                        totals['extra_keys_rows'] += 1
                        for name in extra:
                            extra_fields[name] += 1
    payload = {'inputs': {'delivery': str(delivery_dir),
                          'schema': str(schema_path)},
               'totals': dict(sorted(totals.items())),
               'missing_by_kind': dict(sorted(by_kind.items())),
               'missing_fields': dict(sorted(missing_fields.items())),
               'extra_fields': dict(sorted(extra_fields.items())),
               'samples': samples}
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / 'summary.json').write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')
    return payload


def main(argv=None):
    parser = argparse.ArgumentParser(description='struct child_keys schema 对账')
    parser.add_argument('--delivery',
                        default='script_model/_out/pool_delivery_full9')
    parser.add_argument('--schema',
                        default='script_model/format/schema/'
                                'atom_effect_v2.schema.json')
    parser.add_argument('--out', required=True)
    args = parser.parse_args(argv)
    summary = run(args.delivery, args.schema, args.out)
    print(json.dumps({key: summary[key] for key in
                      ('totals', 'missing_by_kind', 'missing_fields',
                       'extra_fields')}, ensure_ascii=False, sort_keys=True))


if __name__ == '__main__':
    main()
