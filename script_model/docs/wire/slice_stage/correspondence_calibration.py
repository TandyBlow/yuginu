# -*- coding: utf-8 -*-
"""correspondence_calibration — 把对应判据接到 G-dynamic / G-review 校准集（340 位点）。

站点集合来自既有 `second-impl-slice-v1.json`（独立提取端，340 条）；本模块用通用
指针映射从源码重算每个站点的 V2 位置，再与账本行、交付记录逐项对账。
不判闭合（那需要 Q-G1..Q-G3 裁定），只判**这次调用 ↔ 这一行是不是同一次出现**。
"""
import collections
import hashlib
import json
import pathlib

from . import correspondence_data, correspondence_map

FORM_BY_SHAPE = {'call_of_call': 'chained_call', 'index_call': 'dynindex',
                 'field_call': 'field'}
STRUCT_KEYS = ['callee', 'args']


def _sha(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def _file_sha(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest()


def _match(site, calls):
    hits = [call for call in calls
            if call['function'] == site.get('function')
            and call['line'] == site.get('line')
            and call['call_text'] == site.get('call_text')]
    if not hits:
        return None, 'T1_site_not_found'
    if len(hits) > 1:
        return None, 'T1_site_ambiguous'
    return hits[0], None


def _struct_check(call, row, records, sha, exits):
    entries = [item for item in row.get('translation') or []
               if item.get('obligation') == 'O-REPR-STRUCT']
    if len(entries) != 1:
        exits.append('T3_key_absent' if not entries else 'T3_key_multiple')
        return 'failed'
    matches = [rec for rec in records if rec.get('id') == entries[0].get('id')]
    if len(matches) != 1:
        exits.append('T3_record_absent' if not matches else 'T3_record_multiple')
        return 'failed'
    record = matches[0]
    evidence = record.get('evidence') or {}
    failed = False
    if evidence.get('source_ptr') != call['ptr']:
        exits.append('T3_record_ptr_mismatch')
        failed = True
    if evidence.get('source_sha256') != sha:
        exits.append('T3_record_sha_mismatch')
        failed = True
    reps = record.get('representations') or []
    payload = (reps[0] if len(reps) == 1 else {}).get('payload') or {}
    if len(reps) != 1 or reps[0].get('kind') != 'struct_slot':
        exits.append('T3_representation')
        return 'failed'
    if payload.get('node_kind') != 'Call':
        exits.append('T3_struct_node_kind')
        failed = True
    if payload.get('child_keys') != STRUCT_KEYS:
        exits.append('T3_struct_child_keys')
        failed = True
    return 'failed' if failed else 'proven'


def check_site(site, call, index, records, sha):
    """单个站点 → {status, exits}。"""
    exits = []
    row = index.get(call['ptr'])
    if row is None:
        exits.append('T2_row_absent')
        return {'status': 'unproven', 'exits': exits}
    bad = False
    if row.get('node_kind') != 'Call':
        exits.append('T2_kind_mismatch')
        bad = True
    if row.get('span') != call['stmt_line']:
        exits.append('T2_span_mismatch')
        bad = True
    expected_form = FORM_BY_SHAPE.get(site.get('shape'))
    callee = row.get('callee') or {}
    if expected_form and callee.get('form') != expected_form:
        exits.append('T2_form_mismatch')
        bad = True
    if site.get('shape') == 'field_call':
        if callee.get('method') != site.get('method') \
                or callee.get('receiver_lexical') != site.get('receiver'):
            exits.append('T2_field_mismatch')
            bad = True
    if bad:
        return {'status': 'disproven', 'exits': exits}
    content = _struct_check(call, row, records, sha, exits)
    return {'status': 'proven', 'content': content, 'exits': exits}


def run(extract_path, zip_path, ledger_path, delivery_dir, out_dir):
    extract = json.loads(pathlib.Path(extract_path).read_text(encoding='utf-8'))
    paths = sorted({site['path'] for site in extract['sites']})
    sources, _ = correspondence_data.zip_sources(zip_path, paths)
    ledger, ledger_meta = correspondence_data.ledger_rows(ledger_path, paths)
    records = correspondence_data.delivery_records(delivery_dir, paths)
    mapped = {path: correspondence_map.map_tree(sources[path]['src'])
              for path in paths}
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    sites, totals = [], collections.Counter()
    reverse_total = collections.Counter()
    with (out / 'sites.jsonl').open('w', encoding='utf-8', newline='\n') as stream:
        for site in extract['sites']:
            path = site['path']
            sha = sources[path]['sha256']
            call, error = _match(site['site'], mapped[path]['calls'])
            row = {'path': path, 'shape': site['site'].get('shape'),
                   'line': site['site'].get('line'),
                   'call_text': site['site'].get('call_text')}
            if error:
                row.update({'status': 'unproven', 'exits': [error]})
            else:
                index, multiple = {}, set()
                for item in ledger.get(path, []):
                    if item.get('ptr') in index:
                        multiple.add(item['ptr'])
                    index[item['ptr']] = item
                check = check_site(site['site'], call, index,
                                   records.get(path, []), sha)
                if call['ptr'] in multiple:
                    check = {'status': 'unproven',
                             'exits': ['T2_row_multiple']}
                row.update({'ptr': call['ptr'], **check})
            totals['sites'] += 1
            totals['status_' + row['status']] += 1
            totals['content_' + str(row.get('content', 'none'))] += 1
            for exit in row['exits']:
                totals['exit:' + exit] += 1
            sites.append(row)
            stream.write(json.dumps(row, ensure_ascii=False,
                                    sort_keys=True) + '\n')
    for path in paths:
        mine = {call['ptr'] for call in mapped[path]['calls']}
        theirs = {row['ptr'] for row in ledger.get(path, [])
                  if row.get('node_kind') in ('Call', 'Invoke')}
        reverse_total['mapped'] += len(mine)
        reverse_total['ledger'] += len(theirs)
        reverse_total['unmatched_source'] += len(mine - theirs)
        reverse_total['unmatched_ledger'] += len(theirs - mine)
        if mine - theirs or theirs - mine:
            reverse_total['scripts_with_diff'] += 1
    from . import correspondence_calibration_controls
    controls = correspondence_calibration_controls.run_controls({
        'extract': extract, 'sources': sources, 'ledger': ledger,
        'records': records, 'mapped': mapped, 'paths': paths})
    payload = {'inputs': {'extract': str(extract_path),
                          'extract_sha256': _sha(
                              pathlib.Path(extract_path).read_text(encoding='utf-8')),
                          'zip_sha256': _file_sha(zip_path),
                          'ledger_sha256': ledger_meta['sha256']},
               'sites': len(sites), 'totals': dict(sorted(totals.items())),
               'reverse': dict(sorted(reverse_total.items())),
               'controls': controls, 'scripts': len(paths)}
    (out / 'summary.json').write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')
    return payload


def main(argv=None):
    import argparse
    parser = argparse.ArgumentParser(description='G-dynamic/G-review 对应核验')
    parser.add_argument('--extract',
                        default='script_model/docs/wire/'
                                'second-impl-slice-v1.json')
    parser.add_argument('--zip', default='D:/software/MDPro3/Data/script.zip')
    parser.add_argument('--ledger',
                        default='script_model/_out/completeness_final/'
                                'node_ledger.jsonl')
    parser.add_argument('--delivery',
                        default='script_model/_out/pool_delivery_full9')
    parser.add_argument('--out', required=True)
    args = parser.parse_args(argv)
    summary = run(args.extract, args.zip, args.ledger, args.delivery, args.out)
    print(json.dumps(summary['totals'], ensure_ascii=False, sort_keys=True))
    print(json.dumps(summary['reverse'], ensure_ascii=False, sort_keys=True))


if __name__ == '__main__':
    main()
