# -*- coding: utf-8 -*-
"""run_exprs — 表达式内容切片的独立提取端。

命令（仓库根目录，PYTHONPATH=script_model/docs/wire）：
    python -m second_impl.run_exprs <discovery.json|-样本> <out.json>

只读固定 zip 源码，按源码身份缓存解析；逐 200 脚本落进度与耗时。
"""
import hashlib
import json
import pathlib
import sys
import time
import zipfile

from . import slice_exprs, source_cache

ZIP = 'D:/software/MDPro3/Data/script.zip'


def extract(discovery_path, out_path):
    """独立提取：逐脚本各顶层函数的调用签名多重集摘要（只读源码）。"""
    discovery = json.loads(pathlib.Path(discovery_path).read_text('utf-8'))
    paths = discovery.get('paths')
    if paths is None:
        paths = sorted({p for fam in discovery['families'].values()
                        for p in fam['paths']})
    paths = sorted(paths)
    digests = {}
    started = time.monotonic()
    checkpoint = pathlib.Path(out_path + '.progress')
    with zipfile.ZipFile(ZIP) as archive:
        loader = lambda path: archive.read(path).decode('utf-8')
        index = source_cache.SourceIndex(loader)
        for done, path in enumerate(paths, 1):
            digests[path] = slice_exprs.digests(index.text(path))
            if done == 1 or done % 200 == 0 or done == len(paths):
                checkpoint.write_text(json.dumps(
                    {'done': done, 'total': len(paths),
                     'elapsed_s': round(time.monotonic() - started, 1)},
                    sort_keys=True) + chr(10), encoding='utf-8')
    payload = {'schema': 'second-impl-exprs-extract-v1',
               'source': {'zip_sha256': hashlib.sha256(
                   pathlib.Path(ZIP).read_bytes()).hexdigest(),
                   'scripts': len(paths),
                   'functions': sum(len(v) for v in digests.values()),
                   'calls': sum(d['calls'] for v in digests.values()
                                for d in v.values())},
               'digests': digests}
    pathlib.Path(out_path).write_text(
        json.dumps(payload, ensure_ascii=False, sort_keys=True) + chr(10),
        encoding='utf-8', newline=chr(10))
    print(f'exprs extract: scripts={len(paths)} '
          f'functions={payload["source"]["functions"]} '
          f'calls={payload["source"]["calls"]}')
    return 0




def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) < 2:
        print(__doc__)
        return 2
    return extract(argv[0], argv[1])


if __name__ == '__main__':
    sys.exit(main())
