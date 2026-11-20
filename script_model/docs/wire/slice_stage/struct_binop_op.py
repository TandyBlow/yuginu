# -*- coding: utf-8 -*-
"""struct_binop_op — BinOp 结构载荷 op 与源码运算符对账（只读）。

节点对应套件只比位置与 node_kind；`struct_slot.op` 此前未在全池核对。
本片逐 BinOp 记录比 `payload.op` 与独立映射的源码运算符。
"""
import argparse
import collections
import json
import pathlib
import zipfile

from . import correspondence_map
from .correspondence_source import constant_names


def run(delivery_dir, zip_path, out_dir):
    archive = zipfile.ZipFile(zip_path)
    consts = constant_names(archive.read('script/constant.lua').decode(
        'utf-8', errors='replace'))
    totals = collections.Counter()
    samples = []
    records = pathlib.Path(delivery_dir) / 'records'
    for item in sorted(records.iterdir()):
        if item.suffix != '.jsonl':
            continue
        path = 'script/' + item.name[:-len('.jsonl')]
        mapped = correspondence_map.map_tree(
            archive.read(path).decode('utf-8', errors='replace'), consts)
        ops = {node['ptr']: node.get('op') for node in mapped['nodes']
               if node.get('v2_kind') == 'BinOp'}
        with item.open(encoding='utf-8') as stream:
            for line in stream:
                record = json.loads(line)
                for rep in record.get('representations') or []:
                    if rep.get('kind') != 'struct_slot':
                        continue
                    payload = rep.get('payload') or {}
                    if payload.get('node_kind') != 'BinOp':
                        continue
                    ptr = record.get('evidence', {}).get('source_ptr')
                    if ptr not in ops:
                        totals['source_missing'] += 1
                        continue
                    totals['rows'] += 1
                    if payload.get('op') != ops[ptr]:
                        totals['op_mismatch'] += 1
                        if len(samples) < 30:
                            samples.append({'id': record.get('id'),
                                            'want': ops[ptr],
                                            'got': payload.get('op')})
    payload = {'inputs': {'delivery': str(delivery_dir), 'zip': str(zip_path)},
               'totals': dict(sorted(totals.items())),
               'samples': samples}
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / 'summary.json').write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')
    return payload


def main(argv=None):
    parser = argparse.ArgumentParser(description='BinOp op 对账')
    parser.add_argument('--delivery',
                        default='script_model/_out/pool_delivery_full9')
    parser.add_argument('--zip', default='D:/software/MDPro3/Data/script.zip')
    parser.add_argument('--out', required=True)
    args = parser.parse_args(argv)
    summary = run(args.delivery, args.zip, args.out)
    print(json.dumps(summary['totals'], ensure_ascii=False, sort_keys=True))


if __name__ == '__main__':
    main()
