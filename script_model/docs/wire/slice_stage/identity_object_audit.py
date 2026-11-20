# -*- coding: utf-8 -*-
"""identity_object_audit — representations[].identity 的源侧核验（只读）。

合同 `identity_object` = `{path: str, function: str|null, script_sha256: hex64}`。
现有核验器不检查 representation 的 identity；本片逐条核键集、脚本存在、SHA 相等、
function 为该脚本顶层声明（或 null）。
"""
import argparse
import collections
import hashlib
import json
import pathlib
import zipfile

from second_impl import lua_parse_stmt

KEYS = {'path', 'function', 'script_sha256'}


def source_facts(archive, path, cache):
    if path not in cache:
        try:
            raw = archive.read(path)
        except KeyError:
            cache[path] = None
            return None
        body = lua_parse_stmt.parse(raw.decode('utf-8', errors='replace'))
        cache[path] = (hashlib.sha256(raw).hexdigest(),
                       {stmt.get('name') for stmt in body
                        if stmt.get('kind') in ('function_def',
                                                'local_function')})
    return cache[path]


def run(delivery_dir, zip_path, out_dir):
    archive = zipfile.ZipFile(zip_path)
    cache = {}
    totals = collections.Counter()
    samples = []
    records = pathlib.Path(delivery_dir) / 'records'
    digest = hashlib.sha256()
    for target in sorted(records.iterdir()):
        if target.suffix != '.jsonl':
            continue
        blob = target.read_bytes()
        digest.update(blob)
        for raw in blob.splitlines():
            record = json.loads(raw.decode('utf-8'))
            for rep in record.get('representations') or []:
                totals['representations'] += 1
                ident = rep.get('identity')
                if ident is None:
                    totals['identity_null'] += 1
                    continue
                totals['identity_object'] += 1
                if set(ident) != KEYS:
                    totals['fail_keys'] += 1
                facts = source_facts(archive, ident.get('path'), cache)
                if facts is None:
                    totals['fail_path'] += 1
                    continue
                sha, functions = facts
                if ident.get('script_sha256') != sha:
                    totals['fail_sha'] += 1
                function = ident.get('function')
                if function is not None and function not in functions:
                    totals['fail_function'] += 1
                    if len(samples) < 20:
                        samples.append({'id': record.get('id'),
                                        'function': function,
                                        'path': ident.get('path')})
    payload = {'inputs': {'delivery': str(delivery_dir), 'zip': str(zip_path),
                          'records_sha256': digest.hexdigest()},
               'totals': dict(sorted(totals.items())),
               'samples': samples}
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / 'summary.json').write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')
    return payload


def main(argv=None):
    parser = argparse.ArgumentParser(description='representation identity 审计')
    parser.add_argument('--delivery',
                        default='script_model/_out/pool_delivery_full9')
    parser.add_argument('--zip', default='D:/software/MDPro3/Data/script.zip')
    parser.add_argument('--out', required=True)
    args = parser.parse_args(argv)
    summary = run(args.delivery, args.zip, args.out)
    print(json.dumps(summary['totals'], ensure_ascii=False, sort_keys=True))


if __name__ == '__main__':
    main()
