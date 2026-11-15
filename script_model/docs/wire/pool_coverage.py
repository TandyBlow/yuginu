# -*- coding: utf-8 -*-
"""pool_coverage — 把「认领预览」与「保真结论」合成为全池覆盖账。

输入：`pool_preview.jsonl`（逐脚本认领数，已由 verify_pool_preview 对总账
校验）＋ V2/zip（现算冻结保真结论）。输出：逐族认领/未认领、以及三类卡数：
  ①structurally_claimable：除 O-FIDELITY 外全部开放实例都被认领；
  ②fidelity_accepted：冻结保真检查器通过；
  ③fully_claimable：①∩②——现行判据下唯一可能闭合的卡。
这是**测量汇总**，不是闭合交付：③ 仍要通过折叠/依赖闭合与双跑核验才算闭合。
"""
import argparse
import collections
import hashlib
import json
import multiprocessing as mp
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1]))

import verify_fidelity_surface as surface  # noqa: E402

def load_preview(path):
    rows = []
    with open(path, encoding='utf-8') as stream:
        for line in stream:
            rows.append(json.loads(line))
    return rows


def fidelity_map(paths, jobs):
    with mp.Pool(jobs) as pool:
        return dict(pool.map(surface.one, paths, chunksize=32))


def sha_file(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest()


def build(preview_path, jobs):
    rows = load_preview(preview_path)
    verdicts = fidelity_map([row['path'] for row in rows], jobs)
    family = {}
    for row in rows:
        for obligation, counts in row['by_family'].items():
            acc = family.setdefault(obligation, {'total': 0, 'claimed': 0,
                                                 'unclaimed': 0})
            for key in acc:
                acc[key] += counts[key]
    structural, accepted, fully = [], [], []
    for row in rows:
        open_obligations = {ob for ob, c in row['by_family'].items()
                            if c['unclaimed'] and ob != 'O-FIDELITY'}
        if not open_obligations:
            structural.append(row['path'])
        ok = verdicts[row['path']] == 'ok'
        if ok:
            accepted.append(row['path'])
        if ok and not open_obligations:
            fully.append(row['path'])
    digest = hashlib.sha256('\n'.join(sorted(fully)).encode('utf-8')).hexdigest()
    return {'schema': 'pool-coverage-v1',
            'inputs': {'preview_sha256': sha_file(preview_path),
                       'preview_rows': len(rows)},
            'scripts': len(rows),
            'instances_total': sum(r['instances_total'] for r in rows),
            'claimed': sum(r['claimed'] for r in rows),
            'unclaimed': sum(r['unclaimed'] for r in rows),
            'by_family': dict(sorted(family.items())),
            'structurally_claimable': len(structural),
            'fidelity_accepted': len(accepted),
            'fully_claimable': len(fully),
            'fully_claimable_sha256': digest,
            'fully_claimable_sample': sorted(fully)[:5],
            'fidelity_tally': dict(sorted(collections.Counter(
                verdicts.values()).items()))}


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('preview')
    parser.add_argument('--out', default=None)
    parser.add_argument('--jobs', type=int, default=8)
    args = parser.parse_args(argv)
    payload = build(args.preview, args.jobs)
    text = json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=1)
    if args.out:
        pathlib.Path(args.out).write_text(text + '\n', encoding='utf-8',
                                          newline='\n')
    print(text)
    return 0


if __name__ == '__main__':
    mp.freeze_support()
    sys.exit(main())
