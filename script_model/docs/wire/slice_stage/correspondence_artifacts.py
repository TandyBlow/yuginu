# -*- coding: utf-8 -*-
"""correspondence_artifacts — 表示库与 `/source` 行的全池身份核验。

1. `v2.sqlite3`：每个冻结脚本恰一行；`sha256` == 自算脚本 sha；status ∈
   {complete, partial}；`error` 为空；`json` 非空；
2. 账本 `/source` 行：每脚本恰 1 条；`source_sha256` 一致；`node_kind==SourceRef`；
   带 `O-FIDELITY` 义务且 `translation` 有唯一条目；
3. `status=partial` 的脚本必须能在账本 `/effects/N` 行里找到「非直接创建」候选
   （公共库返回效果），与 effects 分片的口径交叉。
"""
import argparse
import collections
import hashlib
import json
import pathlib
import re
import sqlite3
import zipfile

from . import correspondence_map
from .correspondence_effects import _is_clone, _is_create

_PATH_RE = re.compile(rb'"path":\s*"([^"]+)"')
_SOURCE_MARK = b'"ptr": "/source"'
_EFFECT_MARK = b'"node_kind": "EffectRecord"'


def _unexplained(doc):
    """V2 文档里带 `unexplained` 的节点 → [(ptr, code)]。"""
    out = []

    def walk(node, ptr):
        if isinstance(node, dict):
            info = node.get('unexplained')
            if isinstance(info, dict) and info.get('code'):
                out.append((ptr, info['code']))
            for key, value in node.items():
                if key != 'text':
                    walk(value, ptr + '/' + key)
        elif isinstance(node, list):
            for index, value in enumerate(node):
                walk(value, ptr + '/' + str(index))

    walk(doc, '')
    return out


def _file_sha(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest()


def run(zip_path, ledger_path, db_path, out_dir):
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    archive = zipfile.ZipFile(zip_path)
    paths = sorted(name for name in archive.namelist()
                   if name.endswith('.lua'))
    shas = {}
    for path in paths:
        shas[path] = hashlib.sha256(archive.read(path)).hexdigest()
    totals = collections.Counter({'scripts': len(paths)})
    samples = []

    db = sqlite3.connect('file:%s?mode=ro' % pathlib.Path(db_path).as_posix(),
                         uri=True)
    v2 = {}
    for path, sha, status, error, js in db.execute(
            'select path, sha256, status, error, json from v2_script'):
        v2[path] = {'sha256': sha, 'status': status, 'error': error,
                    'json': js, 'doc': None}
    for path in v2:
        if v2[path]['status'] == 'partial' and v2[path]['json']:
            v2[path]['doc'] = json.loads(v2[path]['json'])
    db.close()
    totals['v2_rows'] = len(v2)
    for path in paths:
        row = v2.get(path)
        if row is None:
            totals['C22_v2_row_missing'] += 1
            continue
        if row['sha256'] != shas[path]:
            totals['C22_v2_sha_mismatch'] += 1
        if row['status'] not in ('complete', 'partial'):
            totals['C22_v2_status'] += 1
        if row['status'] == 'partial':
            totals['v2_partial'] += 1
            hits = _unexplained(row['doc'] or {})
            totals['partial_unexplained_nodes'] += len(hits)
            codes = [code for _ptr, code in hits]
            if any(code != 'lib_created_effect' for code in codes):
                totals['C22_partial_unexplained_other'] += 1
            if len((row['doc'] or {}).get('unexplained_ids') or []) != len(hits):
                totals['C22_partial_unexplained_ids'] += 1
        if row['error']:
            totals['C22_v2_error'] += 1
        if not row['json']:
            totals['C22_v2_json_empty'] += 1
    for path in v2:
        if path not in shas:
            totals['C22_v2_extra_row'] += 1
    partial = {path for path, row in v2.items()
               if row['status'] == 'partial'}

    source_rows, effect_rows = collections.defaultdict(list), collections.defaultdict(list)
    for raw in open(ledger_path, 'rb'):
        match = _PATH_RE.search(raw)
        if match is None:
            continue
        path = match.group(1).decode('utf-8')
        if _SOURCE_MARK in raw:
            source_rows[path].append(json.loads(raw.decode('utf-8')))
        elif _EFFECT_MARK in raw and path in partial:
            effect_rows[path].append(json.loads(raw.decode('utf-8')))

    for path in paths:
        rows = source_rows.get(path) or []
        if not rows:
            totals['C22_source_missing'] += 1
            continue
        if len(rows) > 1:
            totals['C22_source_multiple'] += 1
            continue
        row = rows[0]
        if row.get('source_sha256') != shas[path]:
            totals['C22_source_sha_mismatch'] += 1
            continue
        if row.get('node_kind') != 'SourceRef':
            totals['C22_source_kind'] += 1
            continue
        if 'O-FIDELITY' not in (row.get('obligations') or []):
            totals['C22_source_obligation'] += 1
            continue
        entries = [item for item in row.get('translation') or []
                   if item.get('obligation') == 'O-FIDELITY']
        expected = f'{path}#/source#O-FIDELITY'
        if len(entries) != 1 or entries[0].get('id') != expected:
            totals['C22_source_translation'] += 1
            continue
        totals['source_proven'] += 1

    for path in sorted(partial):
        mapped = correspondence_map.map_tree(
            archive.read(path).decode('utf-8', errors='replace'))
        by_ptr = {call['ptr']: call for call in mapped['calls']}
        found = False
        for row in effect_rows.get(path, []):
            cand = (row.get('source_candidates') or [None])[0]
            call = by_ptr.get(cand)
            ok = _is_create(call) if row.get('origin') == 'create' \
                else _is_clone(call)
            if not ok:
                found = True
                break
        totals['partial_with_nondirect' if found
               else 'C22_partial_without_nondirect'] += 1
        if not found and len(samples) < 50:
            samples.append({'path': path})
    payload = {'inputs': {'zip': str(zip_path), 'zip_sha256': _file_sha(zip_path),
                          'ledger': str(ledger_path),
                          'ledger_sha256': _file_sha(ledger_path),
                          'db': str(db_path)},
               'totals': dict(sorted(totals.items())),
               'samples': samples}
    (out / 'summary.json').write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')
    return payload


def main(argv=None):
    parser = argparse.ArgumentParser(description='表示库与 /source 行核验')
    parser.add_argument('--zip', default='D:/software/MDPro3/Data/script.zip')
    parser.add_argument('--ledger',
                        default='script_model/_out/completeness_final/'
                                'node_ledger.jsonl')
    parser.add_argument('--db', default='script_model/_out/v2.sqlite3')
    parser.add_argument('--out', required=True)
    args = parser.parse_args(argv)
    summary = run(args.zip, args.ledger, args.db, args.out)
    print(json.dumps(summary['totals'], ensure_ascii=False, sort_keys=True))


if __name__ == '__main__':
    main()
