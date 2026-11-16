# -*- coding: utf-8 -*-
"""run_review — G-review 切片的独立提取端（位点内容 + 装配角色）。

命令（仓库根目录，PYTHONPATH=script_model/docs/wire）：
    python -m second_impl.run_review extract <discovery.json> <out.json>

比较与负控制在独立包之外（`slice_stage/run_stage.py review-compare` /
`review-negatives`），那里才允许读生产 V2 结构。
"""
import hashlib
import json
import pathlib
import sys
import zipfile

from . import slice_factory, slice_role, slice_sites

ZIP = 'D:/software/MDPro3/Data/script.zip'


def _loader(archive):
    return lambda path: archive.read(path).decode('utf-8')


def extract(discovery_path, out_path):
    """独立提取：逐 call_of_call 位点解析工厂关系（只读源码）。"""
    discovery = json.loads(pathlib.Path(discovery_path).read_text('utf-8'))
    paths = sorted(discovery['families']['G-dynamic']['paths'])
    with zipfile.ZipFile(ZIP) as archive:
        loader = _loader(archive)
        facts = {}
        for path in paths:
            src = loader(path)
            sites = slice_sites.sites_of(src)
            facts[path] = (slice_factory.factory_facts(path, src, sites,
                                                      loader)
                           + slice_factory.dynamic_callee_facts(sites))
    payload = {'schema': 'second-impl-factory-extract-v1',
               'source': {'zip_sha256': hashlib.sha256(
                   pathlib.Path(ZIP).read_bytes()).hexdigest(),
                   'scripts': len(paths)},
               'facts': facts}
    pathlib.Path(out_path).write_text(
        json.dumps(payload, ensure_ascii=False, sort_keys=True) + chr(10),
        encoding='utf-8', newline=chr(10))
    total = sum(len(v) for v in facts.values())
    print(f'factory extract: scripts={len(paths)} sites={total}')
    return 0


REVIEW = ('RDComplete', 'CalculateDamage')


def extract_review(discovery_path, out_path):
    """独立提取：逐 G-review 位点取内容与所在函数的装配角色（只读源码）。"""
    discovery = json.loads(pathlib.Path(discovery_path).read_text('utf-8'))
    paths = sorted(discovery['families']['G-review']['paths'])
    with zipfile.ZipFile(ZIP) as archive:
        facts = {}
        for path in paths:
            src = archive.read(path).decode('utf-8')
            sites = [site for site in slice_sites.sites_of(src)
                     if site.get('method') in REVIEW and
                     site.get('receiver') == 'Duel']
            facts[path] = slice_role.role_facts(path, src, sites)
    payload = {'schema': 'second-impl-review-extract-v1',
               'source': {'zip_sha256': hashlib.sha256(
                   pathlib.Path(ZIP).read_bytes()).hexdigest(),
                   'scripts': len(paths)},
               'facts': facts}
    pathlib.Path(out_path).write_text(
        json.dumps(payload, ensure_ascii=False, sort_keys=True) + chr(10),
        encoding='utf-8', newline=chr(10))
    print(f'review extract: scripts={len(paths)} '
          f'sites={sum(len(v) for v in facts.values())}')
    return 0


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv:
        print(__doc__)
        return 2
    if argv[0] == 'extract':
        return extract(argv[1], argv[2])
    if argv[0] == 'extract-review':
        return extract_review(argv[1], argv[2])
    print(f'unknown command {argv[0]} (compare/negatives live in '
          f'slice_stage.run_stage)')
    return 2


if __name__ == '__main__':
    sys.exit(main())
