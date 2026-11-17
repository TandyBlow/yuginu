# -*- coding: utf-8 -*-
"""correspondence_decl — 全池 O-DECL-ATTR 内容核验（实参 + effect_binding）。

对每条 `decl_slot` 记录：
1. 记录身份：representation 恰 1 个 `decl_slot`；`evidence.source_ptr/sha256` 一致；
2. 实参：与源码 `args[0]` 的种类/字面量一致；非字面量须有 `parent_struct`，
   `slot_ptr == <ptr>/args/0`，`key` == 该行 `O-REPR-STRUCT` 的 id；
3. 绑定：`effect_binding` 必须等于**词法唯一可见**的那个创建/克隆值指针
   （可见性按 V2 指针的块路径判，见 `correspondence_binding`）。
`effect_binding` 为 null、唯一绑定判不出、RHS 不是 CreateEffect/Clone 时如实未判。
"""
import argparse
import collections
import hashlib
import json
import pathlib
import re
import zipfile

from . import correspondence_map
from .correspondence_decl_check import _check_record

_PATH_RE = re.compile(rb'"path":\s*"([^"]+)"')
_MARK = (b'"obligation": "O-DECL-ATTR"', b'"obligation":"O-DECL-ATTR"')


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
                if any(mark in raw for mark in _MARK)]


def run(zip_path, ledger_path, delivery_dir, out_dir, limit=None,
        progress=None):
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    archive = zipfile.ZipFile(zip_path)
    from .correspondence_source import constant_names
    consts = constant_names(archive.read('script/constant.lua').decode(
        'utf-8', errors='replace'))
    totals = collections.Counter()
    samples = []
    bad_scripts = set()
    state = {'path': None, 'rows': [], 'scripts': 0}

    def flush():
        path, rows = state['path'], state['rows']
        state['rows'] = []
        if path is None or (limit is not None and state['scripts'] >= limit):
            return
        state['scripts'] += 1
        try:
            raw = archive.read(path)
        except KeyError:
            totals['missing_source_script'] += 1
            return
        sha = hashlib.sha256(raw).hexdigest()
        mapped = correspondence_map.map_tree(
            raw.decode('utf-8', errors='replace'), consts)
        by_ptr = {call['ptr']: call for call in mapped['calls']}
        index = {row['ptr']: row for row in rows}
        defs = collections.defaultdict(list)
        for item in mapped['locals'] + mapped['assigns']:
            defs[(item['function'], item['name'])].append(item)
        totals['scripts'] += 1
        for record in _records(delivery_dir, path):
            ptr = (record.get('evidence') or {}).get('source_ptr')
            call = by_ptr.get(ptr)
            if call is None:
                totals['decl_ptr_not_call'] += 1
                continue
            if call['shape'] == 'field_call' \
                    and call.get('receiver_kind') != 'name':
                totals['decl_shape_out'] += 1
                continue
            if call['shape'] != 'invoke' and call['shape'] != 'field_call':
                totals['decl_shape_out'] += 1
                continue
            totals['decl_records'] += 1
            before = (totals['C10_binding_mismatch'], totals['arg_failed'])
            _check_record(record, index.get(ptr) or {}, call, defs, by_ptr,
                          sha, totals)
            after = (totals['C10_binding_mismatch'], totals['arg_failed'])
            if after != before:
                bad_scripts.add(path)
                if len(samples) < 50:
                    samples.append({'path': path, 'ptr': ptr,
                                    'method': call.get('method'),
                                    'binding': after[0] > before[0],
                                    'arg': after[1] > before[1]})
        if progress and totals['scripts'] % 500 == 0:
            progress(f"scripts {totals['scripts']}")

    digest = hashlib.sha256()
    lines = 0
    with open(ledger_path, 'rb') as stream:
        for raw in stream:
            digest.update(raw)
            lines += 1
            match = _PATH_RE.search(raw)
            if match is None:
                continue
            path = match.group(1).decode('utf-8')
            if path != state['path']:
                flush()
                state['path'] = path
            state['rows'].append(json.loads(raw.decode('utf-8')))
    flush()
    payload = {'inputs': {'zip': str(zip_path), 'zip_sha256': _file_sha(zip_path),
                          'ledger': str(ledger_path),
                          'ledger_sha256': digest.hexdigest(),
                          'ledger_lines': lines,
                          'delivery': str(delivery_dir)},
               'totals': dict(sorted(totals.items())),
               'scripts_with_content_failure': len(bad_scripts),
               'samples': samples}
    (out / 'summary.json').write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')
    return payload


def main(argv=None):
    parser = argparse.ArgumentParser(description='全池 O-DECL-ATTR 内容核验')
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
