# -*- coding: utf-8 -*-
"""correspondence — 切片 S 的对应核验全流程（源码 → 账本行 → 交付记录）。

切片 S = 具名函数声明体顶层、接收者为简单名字的冒号调用语句。判据见
`second-impl-correspondence-v1.md`；本模块只执行，不改判据。
用法：
    python -m slice_stage.correspondence --zip ... --ledger ... --delivery ... \
        --contract ... --out ... --limit 25
"""
import argparse
import collections
import hashlib
import json
import pathlib

from . import (correspondence_checks, correspondence_controls,
               correspondence_data, correspondence_reverse,
               correspondence_source)


def _file_sha(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest()


def run(zip_path, ledger_path, delivery_dir, contract_path, out_dir,
        limit=25, progress=None):
    paths = correspondence_data.script_paths(zip_path, limit)
    sources, constants = correspondence_data.zip_sources(zip_path, paths)
    consts = correspondence_source.constant_names(constants)
    ledger, ledger_meta = correspondence_data.ledger_rows(
        ledger_path, paths, progress)
    records = correspondence_data.delivery_records(delivery_dir, paths)
    endpoints = correspondence_data.contract_endpoints(contract_path)

    model = {'paths': paths, 'sources': sources, 'ledger': ledger,
             'records': records, 'endpoints': endpoints, 'consts': consts,
             'slices': {}, 'baseline': {}}
    scripts, totals = {}, collections.Counter()
    reverse_all = collections.Counter()
    records_reverse = {'records': 0, 'matched': 0, 'unmatched': 0,
                       'mismatched': 0, 'ledger_duplicate_ids': 0}
    records_bad = []
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    with (out / 'calls.jsonl').open('w', encoding='utf-8', newline='\n') as calls_out:
        for path in paths:
            slice_result = correspondence_source.slice_of(
                sources[path]['src'], consts)
            model['slices'][path] = slice_result
            results, anchors = correspondence_checks.check_calls(
                slice_result, ledger.get(path, []), records.get(path, []),
                endpoints, sources[path]['sha256'])
            model['baseline'][path] = results
            reverse = correspondence_reverse.check_reverse(
                slice_result, ledger.get(path, []),
                {call['ptr'] for call in slice_result['calls']})
            rec_reverse = correspondence_reverse.check_records(
                ledger.get(path, []), records.get(path, []))
            for result in results:
                calls_out.write(json.dumps(dict(result, path=path),
                                           ensure_ascii=False,
                                           sort_keys=True) + '\n')
                totals['calls'] += 1
                if not result['index_anchored']:
                    totals['index_not_anchored'] += 1
                if result.get('index_anchor'):
                    totals['index_anchor_' + result['index_anchor']] += 1
                totals['correspondence_' + result['correspondence']] += 1
                totals['content_' + result['content']] += 1
                if result['content_reason']:
                    totals['reason:' + result['content_reason']] += 1
                for exit in result['exits']:
                    totals['exit:' + exit] += 1
            proven = {result['ptr'] for result in results
                      if result['content'] == 'proven'}
            for call in slice_result['calls']:
                for arg in call['args']:
                    label = str(arg['value_kind'])
                    totals['arg_' + label] += 1
                    if call['ptr'] in proven:
                        totals['arg_compared_' + label] += 1
            reverse_all.update(reverse['out_of_scope'])
            reverse_all['matched'] += reverse['matched']
            reverse_all['unattributed'] += len(reverse['unattributed'])
            records_reverse['records'] += rec_reverse['records']
            records_reverse['matched'] += rec_reverse['matched']
            records_reverse['unmatched'] += len(rec_reverse['unmatched'])
            records_reverse['mismatched'] += len(rec_reverse['mismatched'])
            records_reverse['ledger_duplicate_ids'] += len(
                rec_reverse['ledger_duplicate_ids'])
            records_bad.extend(dict(item, path=path)
                               for item in (rec_reverse['unmatched']
                                            + rec_reverse['mismatched']))
            scripts[path] = {
                'sha256': sources[path]['sha256'],
                'functions_in_scope': sum(1 for block in slice_result['blocks']
                                          if block['in_scope']),
                'functions_out_of_scope': sum(1 for block in slice_result['blocks']
                                              if not block['in_scope']),
                'calls': len(results),
                'skipped': slice_result['skipped'],
                'anchors': anchors,
                'reverse': reverse,
                'records_reverse': rec_reverse}
            if progress:
                progress(f'{path}: {len(results)} calls')
    controls = correspondence_controls.run_controls(model)
    summary = {
        'inputs': {'zip': str(zip_path), 'zip_sha256': _file_sha(zip_path),
                   'ledger': str(ledger_path), 'ledger_sha256':
                   ledger_meta['sha256'], 'ledger_lines': ledger_meta['lines'],
                   'delivery': str(delivery_dir),
                   'contract': str(contract_path)},
        'slice': {'paths': len(paths), 'rule':
                  'sorted(script/c*.lua)[:limit]；不是抽样'},
        'totals': dict(sorted(totals.items())),
        'reverse': dict(sorted(reverse_all.items())),
        'records_reverse': dict(records_reverse,
                                samples=records_bad[:10]),
        'controls': controls,
        'scripts': scripts}
    (out / 'summary.json').write_text(
        json.dumps(summary, ensure_ascii=False, indent=1), encoding='utf-8')
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description='切片 S 对应核验')
    parser.add_argument('--zip', default='D:/software/MDPro3/Data/script.zip')
    parser.add_argument('--ledger',
                        default='script_model/_out/completeness_final/'
                                'node_ledger.jsonl')
    parser.add_argument('--delivery',
                        default='script_model/_out/pool_delivery_full9')
    parser.add_argument('--contract',
                        default='script_model/docs/wire/closure_contract/'
                                'primitive_contract.json')
    parser.add_argument('--out', required=True)
    parser.add_argument('--limit', type=int, default=25)
    args = parser.parse_args(argv)
    summary = run(args.zip, args.ledger, args.delivery, args.contract,
                  args.out, args.limit, progress=print)
    print(json.dumps(summary['totals'], ensure_ascii=False, sort_keys=True))
    for control in summary['controls']:
        print(control['id'], control['class'], 'caught=%s' % control['caught'],
              control['observed'])


if __name__ == '__main__':
    main()
