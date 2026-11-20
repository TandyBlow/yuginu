# -*- coding: utf-8 -*-
"""summary_manifest_hash — summary.manifest_sha256 的约定核对（只读）。

生成器把每行 canonical JSON **不带换行**地累加求 SHA；文件本身的 SHA 含换行。
本片同时算两种约定，报告 summary 字段匹配哪一种；不判哪种正确。
"""
import argparse
import hashlib
import json
import pathlib


def conventions(manifest_path):
    raw = pathlib.Path(manifest_path).read_bytes()
    file_sha = hashlib.sha256(raw).hexdigest()
    lines = raw.decode('utf-8').splitlines()
    concat = ''.join(json.dumps(json.loads(line), ensure_ascii=False,
                                sort_keys=True) for line in lines)
    return file_sha, hashlib.sha256(concat.encode('utf-8')).hexdigest()


def run(delivery_dir, out_dir):
    base = pathlib.Path(delivery_dir)
    summary = json.loads((base / 'summary.json').read_text(encoding='utf-8'))
    file_sha, concat_sha = conventions(base / 'manifest.jsonl')
    claimed = summary.get('manifest_sha256')
    payload = {'inputs': {'delivery': str(delivery_dir)},
               'manifest_sha256': claimed,
               'file_sha256': file_sha,
               'concat_lines_sha256': concat_sha,
               'matches_file': claimed == file_sha,
               'matches_concat_lines': claimed == concat_sha,
               'totals': summary.get('totals'),
               'arithmetic_ok': (
                   summary.get('totals', {}).get('claimed') ==
                   summary.get('totals', {}).get('records') and
                   summary.get('totals', {}).get('claimed', 0) +
                   summary.get('totals', {}).get('unclaimed', 0) ==
                   summary.get('totals', {}).get('instances'))}
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / 'summary.json').write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')
    return payload


def main(argv=None):
    parser = argparse.ArgumentParser(description='summary manifest hash 约定核对')
    parser.add_argument('--delivery',
                        default='script_model/_out/pool_delivery_full9')
    parser.add_argument('--out', required=True)
    args = parser.parse_args(argv)
    summary = run(args.delivery, args.out)
    print(json.dumps({key: summary[key] for key in
                      ('matches_file', 'matches_concat_lines',
                       'arithmetic_ok')}, ensure_ascii=False, sort_keys=True))


if __name__ == '__main__':
    main()
