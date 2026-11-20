# -*- coding: utf-8 -*-
"""manifest_source_audit — manifest 路径覆盖与源 SHA 核验（只读）。

`verify_pool_delivery.py` 只遍历 manifest 中已有的卡；manifest 少一行会静默跳过整卡。
本片核：manifest 路径集合 == zip 内 `.lua` 集合；每行 `script_sha256` == zip 文件 SHA。
"""
import argparse
import collections
import hashlib
import json
import pathlib
import zipfile


def run(delivery_dir, zip_path, out_dir):
    base = pathlib.Path(delivery_dir)
    archive = zipfile.ZipFile(zip_path)
    files = {name for name in archive.namelist() if name.endswith('.lua')}
    totals = collections.Counter({'zip_lua': len(files)})
    paths = set()
    bad = []
    with (base / 'manifest.jsonl').open(encoding='utf-8') as stream:
        for line in stream:
            row = json.loads(line)
            path = row.get('path')
            paths.add(path)
            totals['manifest_rows'] += 1
            try:
                raw = archive.read(path)
            except KeyError:
                totals['path_absent'] += 1
                continue
            if hashlib.sha256(raw).hexdigest() != row.get('script_sha256'):
                totals['sha_mismatch'] += 1
                if len(bad) < 20:
                    bad.append(path)
    totals['missing_from_manifest'] = len(files - paths)
    totals['extra_in_manifest'] = len(paths - files)
    payload = {'inputs': {'delivery': str(delivery_dir), 'zip': str(zip_path)},
               'totals': dict(sorted(totals.items())),
               'sha_mismatches': bad,
               'missing_sample': sorted(files - paths)[:20],
               'extra_sample': sorted(paths - files)[:20]}
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / 'summary.json').write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')
    return payload


def main(argv=None):
    parser = argparse.ArgumentParser(description='manifest 覆盖与源 SHA')
    parser.add_argument('--delivery',
                        default='script_model/_out/pool_delivery_full9')
    parser.add_argument('--zip', default='D:/software/MDPro3/Data/script.zip')
    parser.add_argument('--out', required=True)
    args = parser.parse_args(argv)
    summary = run(args.delivery, args.zip, args.out)
    print(json.dumps(summary['totals'], ensure_ascii=False, sort_keys=True))


if __name__ == '__main__':
    main()
