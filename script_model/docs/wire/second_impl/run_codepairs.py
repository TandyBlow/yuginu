# -*- coding: utf-8 -*-
"""run_codepairs — 码册切片：全语料独立枚举 (类型组合, 码) 对。

命令（仓库根目录，PYTHONPATH=script_model/docs/wire）：
    python -m second_impl.run_codepairs <out.json>

只读固定 zip 与冻结码册文件；按源码身份缓存解析，逐 2000 脚本落进度与耗时。
"""
import hashlib
import json
import pathlib
import sys
import time
import zipfile

from . import slice_discover, slice_effects, source_cache

ZIP = 'D:/software/MDPro3/Data/script.zip'


def code_pairs(out_path):
    """全语料独立枚举 (类型组合, 码) 对，并标注是否在冻结码册。"""
    contract = slice_discover.contract_methods()
    roster = _roster_pairs()
    counts = {}
    checkpoint = pathlib.Path(out_path + '.progress')
    started = time.monotonic()
    with zipfile.ZipFile(ZIP) as archive:
        loader = lambda path: archive.read(path).decode('utf-8')
        index = source_cache.SourceIndex(loader)
        names = sorted(n for n in archive.namelist() if n.endswith('.lua'))
        last = [started]
        for done, name in enumerate(names, 1):
            for fact in slice_effects.effect_facts(index.text(name), name,
                                                   loader, index):
                type_text = fact.get('type_text')
                code = fact.get('code_text')
                if not code:
                    continue
                key = (type_text or '', code)
                counts[key] = counts.get(key, 0) + 1
            now = time.monotonic()
            if (done == 1 or done % 500 == 0 or done == len(names) or
                    now - last[0] >= 10):
                last[0] = now
                checkpoint.write_text(
                    json.dumps({'done': done, 'total': len(names),
                                'elapsed_s': round(now - started, 1),
                                'pairs': len(counts),
                                'cache': index.counters},
                               sort_keys=True) + chr(10), encoding='utf-8')
                print(f'progress {done}/{len(names)} pairs={len(counts)} '
                      f'{now - started:.1f}s', flush=True)
    entries = [{'type_text': key[0], 'code': key[1], 'sites': value,
                'in_roster': key in roster}
               for key, value in sorted(counts.items(),
                                        key=lambda kv: (-kv[1], kv[0]))]
    payload = {'schema': 'second-impl-code-pairs-v1',
               'source': {'zip_sha256': hashlib.sha256(
                   pathlib.Path(ZIP).read_bytes()).hexdigest()},
               'contract_methods': len(contract),
               'roster_pairs': len(roster),
               'pairs_total': len(entries),
               'sites_total': sum(e['sites'] for e in entries),
               'in_roster_sites': sum(e['sites'] for e in entries
                                      if e['in_roster']),
               'entries': entries}
    pathlib.Path(out_path).write_text(
        json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=1)
        + chr(10), encoding='utf-8', newline=chr(10))
    print(json.dumps({k: payload[k] for k in
                      ('pairs_total', 'sites_total', 'in_roster_sites')}))
    return 0


def _roster_pairs():
    """冻结码册的 (effect_type, code) 组合（只读合同文件）。"""
    import pathlib as _path
    contract = _path.Path(__file__).resolve().parent.parent / 'closure_contract'
    data = json.loads((contract / 'criteria.json').read_text('utf-8'))
    return {(row.get('effect_type'), row.get('code'))
            for row in data.get('code_roster') or []}


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv:
        print(__doc__)
        return 2
    return code_pairs(argv[0])


if __name__ == '__main__':
    sys.exit(main())
