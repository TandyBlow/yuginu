# -*- coding: utf-8 -*-
"""target_refs_targets — 引用目标函数是否真实存在（只读，不判键空间裁定）。

对每条 `evidence.target_refs` 的 `<path>#/functions/<name>`：在冻结 zip 的该脚本里
找同名顶层函数声明，并核 `sha256` 是否等于该脚本自算 SHA。键空间是否属 Ω 另见
`target-refs-key-space-v1.md`；本片只回答「目标定义在不在」。
"""
import argparse
import collections
import hashlib
import json
import pathlib
import zipfile

from second_impl import lua_parse_stmt


def functions_of(src):
    body = lua_parse_stmt.parse(src)
    return {stmt.get('name') for stmt in body
            if stmt.get('kind') in ('function_def', 'local_function')}


def collect(delivery_dir):
    refs = {}
    records = pathlib.Path(delivery_dir) / 'records'
    for target in sorted(records.iterdir()):
        if target.suffix != '.jsonl':
            continue
        with target.open(encoding='utf-8') as stream:
            for line in stream:
                record = json.loads(line)
                for ref in (record.get('evidence') or {}).get(
                        'target_refs') or []:
                    path = ref.get('path') or ''
                    key = ref.get('key') or ''
                    prefix = path + '#/functions/'
                    name = key[len(prefix):] if key.startswith(prefix) else None
                    refs.setdefault((path, name), ref.get('sha256'))
    return refs


def run(delivery_dir, zip_path, out_dir):
    refs = collect(delivery_dir)
    totals = collections.Counter({'distinct_targets': len(refs)})
    samples = []
    archive = zipfile.ZipFile(zip_path)
    by_path = collections.defaultdict(list)
    for (path, name), sha in refs.items():
        by_path[path].append((name, sha))
    for path, items in sorted(by_path.items()):
        try:
            raw = archive.read(path)
        except KeyError:
            totals['missing_script'] += len(items)
            if len(samples) < 20:
                samples.append({'path': path, 'reason': 'script_absent'})
            continue
        sha = hashlib.sha256(raw).hexdigest()
        functions = functions_of(raw.decode('utf-8', errors='replace'))
        for name, claimed in items:
            totals['targets'] += 1
            if name is None or name not in functions:
                totals['function_absent'] += 1
                if len(samples) < 20:
                    samples.append({'path': path, 'function': name})
                continue
            if claimed is not None and claimed != sha:
                totals['sha_mismatch'] += 1
                if len(samples) < 20:
                    samples.append({'path': path, 'function': name,
                                    'sha_mismatch': True})
    payload = {'inputs': {'delivery': str(delivery_dir), 'zip': str(zip_path)},
               'totals': dict(sorted(totals.items())),
               'samples': samples}
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / 'summary.json').write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')
    return payload


def main(argv=None):
    parser = argparse.ArgumentParser(description='target_refs 目标函数存在性')
    parser.add_argument('--delivery',
                        default='script_model/_out/pool_delivery_full9')
    parser.add_argument('--zip', default='D:/software/MDPro3/Data/script.zip')
    parser.add_argument('--out', required=True)
    args = parser.parse_args(argv)
    summary = run(args.delivery, args.zip, args.out)
    print(json.dumps(summary['totals'], ensure_ascii=False, sort_keys=True))


if __name__ == '__main__':
    main()
