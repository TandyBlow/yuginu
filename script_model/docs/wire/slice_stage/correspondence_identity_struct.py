# -*- coding: utf-8 -*-
"""correspondence_identity_struct — O-IDENT 其余规则的**结构**对应核验。

只判链的结构，不判身份语义（`recv_kind` 与规则含义未裁定）：

- `chain` 非空，且每个元素都是可解析的源码指针（节点、其前缀块、或函数根）；
- `chain[-1] == source_ptr`（`IR-PARAM-SELF` 例外，见下）；
- `IR-PARAM-SELF` / `IR-PARAM-HANDLER` / `IR-ALIAS`：`chain[0]` == 所在函数根。

`IR-PARAM-SELF` 的链尾在多脚本里是 handler 语句而非调用点（观测），本片记
`tail_exception` 不判失败。其余规则若链尾不是调用点，记 `C19_tail`。
"""
import argparse
import collections
import hashlib
import json
import pathlib
import zipfile

from . import correspondence_map

_MARKS = (b'"obligation": "O-IDENT"', b'"obligation":"O-IDENT"')
HEAD_ROOT_RULES = ('IR-PARAM-SELF', 'IR-PARAM-HANDLER', 'IR-ALIAS')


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
                if any(mark in raw for mark in _MARKS)]


def _valid_pointers(mapped):
    valid = {'/functions/' + name for name in mapped['functions']}
    for node in mapped['nodes']:
        ptr = node['ptr']
        while ptr and ptr not in valid:
            valid.add(ptr)
            ptr = ptr.rsplit('/', 1)[0] if '/' in ptr else ''
    return valid


def _check(record, call, valid, sha, totals):
    reps = record.get('representations') or []
    if len(reps) != 1 or reps[0].get('kind') != 'identity_proof':
        totals['C19_representation'] += 1
        return
    if (record.get('evidence') or {}).get('source_sha256') != sha:
        totals['C19_sha_mismatch'] += 1
        return
    payload = reps[0].get('payload') or {}
    chain = payload.get('chain') or []
    rule = payload.get('rule_id')
    if not chain:
        totals['C19_chain_empty'] += 1
        return
    if any(ptr not in valid for ptr in chain):
        totals['C19_chain_pointer'] += 1
        return
    if rule in HEAD_ROOT_RULES:
        expected = '/functions/' + call['function']
        if chain[0] != expected:
            totals['C19_head'] += 1
            return
    if chain[-1] != call['ptr']:
        if rule == 'IR-PARAM-SELF':
            totals['tail_exception'] += 1
            totals['struct_ok'] += 1
            return
        totals['C19_tail'] += 1
        return
    totals['struct_ok'] += 1


def run(zip_path, ledger_path, delivery_dir, out_dir, limit=None,
        progress=None):
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    archive = zipfile.ZipFile(zip_path)
    from .correspondence_source import constant_names
    consts = constant_names(archive.read('script/constant.lua').decode(
        'utf-8', errors='replace'))
    paths = sorted(name for name in archive.namelist()
                   if name.endswith('.lua'))
    totals = collections.Counter()
    samples = []
    done = 0
    for path in paths:
        if limit is not None and done >= limit:
            break
        done += 1
        try:
            raw = archive.read(path)
        except KeyError:
            totals['missing_source_script'] += 1
            continue
        sha = hashlib.sha256(raw).hexdigest()
        mapped = correspondence_map.map_tree(
            raw.decode('utf-8', errors='replace'), consts)
        by_ptr = {call['ptr']: call for call in mapped['calls']}
        valid = _valid_pointers(mapped)
        totals['scripts'] += 1
        for record in _records(delivery_dir, path):
            ptr = (record.get('evidence') or {}).get('source_ptr')
            call = by_ptr.get(ptr)
            if call is None:
                totals['identity_ptr_not_call'] += 1
                continue
            totals['records'] += 1
            before = sum(value for name, value in totals.items()
                         if name.startswith('C19_'))
            _check(record, call, valid, sha, totals)
            after = sum(value for name, value in totals.items()
                        if name.startswith('C19_'))
            if after != before and len(samples) < 50:
                samples.append({'path': path, 'ptr': ptr,
                                'rule': ((record.get('representations') or
                                          [{}])[0].get('payload') or {})
                                .get('rule_id')})
        if progress and done % 2000 == 0:
            progress(f"scripts {done}")
    payload = {'inputs': {'zip': str(zip_path), 'zip_sha256': _file_sha(zip_path),
                          'ledger': str(ledger_path),
                          'ledger_sha256': _file_sha(ledger_path),
                          'delivery': str(delivery_dir)},
               'totals': dict(sorted(totals.items())),
               'samples': samples}
    (out / 'summary.json').write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')
    return payload


def main(argv=None):
    parser = argparse.ArgumentParser(description='O-IDENT 结构对应核验')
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
