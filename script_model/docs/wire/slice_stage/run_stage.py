# -*- coding: utf-8 -*-
"""run_stage — 比较阶段与负控制驱动（独立包之外，允许读生产 V2）。

命令（仓库根目录）：
    python -m script_model.docs.wire.slice_stage.run_stage compare   <extract.json> <out.jsonl>
    python -m script_model.docs.wire.slice_stage.run_stage negatives <out.json>

数据流边界：本模块读独立侧已固化的 extract 产物与固定源码，再读生产 V2 做中性
对账；不把生产结果回喂给独立提取端（提取已在前一阶段结束）。
"""
import hashlib
import json
import pathlib
import sys
import zipfile

from second_impl import slice_sites

from . import compare_stage, prod_nodes, negatives_stage

ZIP = 'D:/software/MDPro3/Data/script.zip'


def _source(path):
    with zipfile.ZipFile(ZIP) as archive:
        return archive.read(path).decode('utf-8')


def _sha(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()


def compare(extract_path, out_path):
    """比较阶段：独立结果 + 生产 V2 → 逐位点中性对账。"""
    from script_model.wire import closure_v2
    payload = json.loads(pathlib.Path(extract_path).read_text('utf-8'))
    rows = []
    for path in sorted(payload['sites']):
        src = _source(path)
        mine = payload['sites'][path]
        ast_calls = slice_sites.call_nodes(src)
        calls = prod_nodes.production_calls(closure_v2.doc(path))
        rows.extend(compare_stage.compare_script(
            path, compare_stage._slice_only(mine,
                                            compare_stage.TARGET_METHODS),
            calls, ast_calls, compare_stage._line_of_span))
    compare_stage.dump(rows, out_path)
    summary = compare_stage.summarize(rows)
    summary_path = pathlib.Path(out_path).with_suffix('.summary.json')
    summary_path.write_text(
        json.dumps({'schema': 'second-impl-slice-compare-v1',
                    'source': payload.get('source'),
                    'sites_considered': compare_stage.TARGET_METHODS,
                    'rows': len(rows), **summary},
                   ensure_ascii=False, sort_keys=True, indent=1) + chr(10),
        encoding='utf-8', newline=chr(10))
    print(json.dumps(summary, ensure_ascii=False))
    return 0


def negatives(out_path):
    """负控制：定点变异必须被独立端或比较端捕获。"""
    payload = negatives_stage.run_all(_source)
    payload['source'] = {'zip_sha256': _sha(ZIP)}
    pathlib.Path(out_path).write_text(
        json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=1)
        + chr(10), encoding='utf-8', newline=chr(10))
    print(json.dumps({k: v['detected'] for k, v in payload['cases'].items()}))
    return 0 if all(v['detected'] for v in payload['cases'].values()) else 1


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv:
        print(__doc__)
        return 2
    if argv[0] == 'compare':
        return compare(argv[1], argv[2])
    if argv[0] == 'negatives':
        return negatives(argv[1] if len(argv) > 1 else 'slice-negatives.json')
    print(f'unknown command {argv[0]}')
    return 2


if __name__ == '__main__':
    sys.exit(main())
