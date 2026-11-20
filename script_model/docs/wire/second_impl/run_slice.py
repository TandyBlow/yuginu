# -*- coding: utf-8 -*-
"""run_slice — 校准切片驱动：发现 → 独立提取 → 比较 → 产物。

命令（在仓库根目录）：
    python -m script_model.docs.wire.second_impl.run_slice discover <out.json>
    python -m script_model.docs.wire.second_impl.run_slice extract  <discovery.json> <out.json>

本模块只做独立侧两阶段：发现集合与提取内容，只读固定 zip 与合同文件，不读
任何生产产物。比较阶段与负控制在独立包之外的 `docs/wire/slice_stage/`，那里才
允许读生产 V2。
"""
import hashlib
import json
import pathlib
import sys
import zipfile

from . import slice_discover, slice_sites  # noqa: F401

ZIP = 'D:/software/MDPro3/Data/script.zip'
CONTRACT = pathlib.Path(__file__).resolve().parent.parent / 'closure_contract'


def _sha(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()


def source_text(path):
    """固定 zip 里的源码文本（只读输入）。"""
    return _source(path)


def _source(path):
    with zipfile.ZipFile(ZIP) as archive:
        return archive.read(path).decode('utf-8')


def discover(out_path):
    contract = slice_discover.contract_methods()
    per_script = slice_discover.scan(ZIP)
    summary, fams = slice_discover.summarize(per_script, contract)
    payload = {'schema': 'second-impl-slice-discovery-v1',
               'source': {'zip_sha256': _sha(ZIP),
                          'scripts': len(per_script)},
               'families': summary}
    pathlib.Path(out_path).write_text(
        json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=1)
        + '\n', encoding='utf-8', newline='\n')
    print(json.dumps(summary, ensure_ascii=False)[:1200])
    return 0


def extract(discovery_path, out_path):
    """独立提取：只读固定源码 + 合同，写出逐位点内容。"""
    discovery = json.loads(pathlib.Path(discovery_path).read_text('utf-8'))
    contract = slice_discover.contract_methods()
    paths = sorted(set(discovery['families']['G-dynamic']['paths']) |
                   set(discovery['families']['G-review']['paths']))
    sites = {}
    for path in paths:
        src = _source(path)
        sites[path] = slice_sites.sites_of(src)
    payload = {'schema': 'second-impl-slice-extract-v1',
               'source': {'zip_sha256': _sha(ZIP), 'scripts': len(paths)},
               'contract_methods_sha256': hashlib.sha256(
                   ('\n'.join(sorted(contract))).encode('utf-8')).hexdigest(),
               'sites': sites}
    pathlib.Path(out_path).write_text(
        json.dumps(payload, ensure_ascii=False, sort_keys=True) + '\n',
        encoding='utf-8', newline='\n')
    total = sum(len(v) for v in sites.values())
    print(f'extract: scripts={len(paths)} sites_total={total}')
    return 0


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv:
        print(__doc__)
        return 2
    command = argv[0]
    if command == 'discover':
        return discover(argv[1] if len(argv) > 1 else 'slice-discovery.json')
    if command == 'extract':
        return extract(argv[1], argv[2])
    print(f'unknown command {command}')
    return 2


if __name__ == '__main__':
    sys.exit(main())
