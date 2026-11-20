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

from . import (lua_parse_stmt, slice_effects, slice_exprs,
               slice_registrations, source_cache)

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




def extract_endpoints(discovery_path, out_path):
    """独立提取：逐脚本终点计数（终点名 → 出现次数）。"""
    discovery = json.loads(pathlib.Path(discovery_path).read_text('utf-8'))
    paths = discovery.get('paths')
    if paths is None:
        paths = sorted({p for fam in discovery['families'].values()
                        for p in fam['paths']})
    paths = sorted(paths)
    from . import slice_endpoints
    facts = {}
    totals = {}
    with zipfile.ZipFile(ZIP) as archive:
        loader = lambda path: archive.read(path).decode('utf-8')
        index = source_cache.SourceIndex(loader)
        for path in paths:
            data = slice_endpoints.counts(
                slice_endpoints.endpoints(index.text(path)))['endpoints']
            facts[path] = data
            for endpoint, count in data.items():
                totals[endpoint] = totals.get(endpoint, 0) + count
    payload = {'schema': 'second-impl-endpoints-extract-v1',
               'source': {'zip_sha256': hashlib.sha256(
                   pathlib.Path(ZIP).read_bytes()).hexdigest(),
                   'scripts': len(paths),
                   'sites': sum(totals.values()),
                   'distinct_endpoints': len(totals)},
               'facts': facts}
    pathlib.Path(out_path).write_text(
        json.dumps(payload, ensure_ascii=False, sort_keys=True) + chr(10),
        encoding='utf-8', newline=chr(10))
    print(f'endpoints extract: scripts={len(paths)} '
          f'sites={payload["source"]["sites"]} '
          f'distinct={payload["source"]["distinct_endpoints"]}')
    return 0


def extract_binding(discovery_path, out_path):
    """独立提取：逐脚本形参、变长标记与局部别名的右值形态计数。"""
    discovery = json.loads(pathlib.Path(discovery_path).read_text('utf-8'))
    paths = discovery.get('paths')
    if paths is None:
        paths = sorted({p for fam in discovery['families'].values()
                        for p in fam['paths']})
    paths = sorted(paths)
    from . import slice_binding
    facts = {}
    totals = {'functions': 0, 'params': 0, 'vararg': 0, 'aliases': 0}
    kinds = {}
    with zipfile.ZipFile(ZIP) as archive:
        loader = lambda path: archive.read(path).decode('utf-8')
        index = source_cache.SourceIndex(loader)
        for path in paths:
            src = index.text(path)
            signatures = slice_binding.function_signatures(src)
            aliases = slice_binding.local_aliases(src)
            summary = slice_binding.summarize(signatures, aliases)
            facts[path] = {'functions': signatures,
                           'alias_kinds': summary['alias_rhs_kinds']}
            totals['functions'] += summary['functions']
            totals['params'] += summary['params']
            totals['vararg'] += summary['vararg_functions']
            totals['aliases'] += summary['aliases']
            for kind, count in summary['alias_rhs_kinds'].items():
                kinds[kind] = kinds.get(kind, 0) + count
    payload = {'schema': 'second-impl-binding-extract-v1',
               'source': {'zip_sha256': hashlib.sha256(
                   pathlib.Path(ZIP).read_bytes()).hexdigest(),
                   'scripts': len(paths), **totals,
                   'alias_rhs_kinds': dict(sorted(kinds.items()))},
               'facts': facts}
    pathlib.Path(out_path).write_text(
        json.dumps(payload, ensure_ascii=False, sort_keys=True) + chr(10),
        encoding='utf-8', newline=chr(10))
    print(f'binding extract: scripts={len(paths)} functions={totals["functions"]} '
          f'params={totals["params"]} vararg={totals["vararg"]} '
          f'aliases={totals["aliases"]}')
    return 0


def extract_literals(discovery_path, out_path):
    """独立提取：逐脚本各顶层函数的字面量（值 + 拼写），并汇总拼写损失。"""
    discovery = json.loads(pathlib.Path(discovery_path).read_text('utf-8'))
    paths = discovery.get('paths')
    if paths is None:
        paths = sorted({p for fam in discovery['families'].values()
                        for p in fam['paths']})
    paths = sorted(paths)
    from . import slice_literals
    facts = {}
    totals = {'literals': 0, 'spelling_differs': 0}
    kinds = {}
    with zipfile.ZipFile(ZIP) as archive:
        loader = lambda path: archive.read(path).decode('utf-8')
        index = source_cache.SourceIndex(loader)
        for path in paths:
            lits = slice_literals.function_literals(index.text(path))
            facts[path] = {name: [[slice_literals.value_key(v), kind, text]
                                  for v, kind, text in rows]
                           for name, rows in lits.items()}
            summary = slice_literals.summarize(lits)
            loss = slice_literals.spelling_loss(lits)
            totals['literals'] += summary['literals']
            totals['spelling_differs'] += loss['spelling_differs_from_value']
            for kind, count in summary['by_spelling'].items():
                kinds[kind] = kinds.get(kind, 0) + count
    payload = {'schema': 'second-impl-literals-extract-v1',
               'source': {'zip_sha256': hashlib.sha256(
                   pathlib.Path(ZIP).read_bytes()).hexdigest(),
                   'scripts': len(paths), 'literals': totals['literals'],
                   'spelling_differs': totals['spelling_differs'],
                   'by_spelling': dict(sorted(kinds.items()))},
               'facts': facts}
    pathlib.Path(out_path).write_text(
        json.dumps(payload, ensure_ascii=False, sort_keys=True) + chr(10),
        encoding='utf-8', newline=chr(10))
    print(f'literals extract: scripts={len(paths)} '
          f'literals={totals["literals"]} '
          f'spelling_differs={totals["spelling_differs"]}')
    return 0


def extract_top_shapes(discovery_path, out_path):
    """独立提取：逐脚本顶层语句形状（不含函数定义）。"""
    discovery = json.loads(pathlib.Path(discovery_path).read_text('utf-8'))
    paths = discovery.get('paths')
    if paths is None:
        paths = sorted({p for fam in discovery['families'].values()
                        for p in fam['paths']})
    paths = sorted(paths)
    from . import slice_shapes
    tops = {}
    with zipfile.ZipFile(ZIP) as archive:
        loader = lambda path: archive.read(path).decode('utf-8')
        index = source_cache.SourceIndex(loader)
        for path in paths:
            tops[path] = [list(shape) for shape in
                          slice_shapes.top_shapes(index.text(path))]
    payload = {'schema': 'second-impl-top-shapes-extract-v1',
               'source': {'zip_sha256': hashlib.sha256(
                   pathlib.Path(ZIP).read_bytes()).hexdigest(),
                   'scripts': len(paths),
                   'statements': sum(len(v) for v in tops.values()),
                   'scripts_with_statements': sum(1 for v in tops.values()
                                                  if v)},
               'tops': tops}
    pathlib.Path(out_path).write_text(
        json.dumps(payload, ensure_ascii=False, sort_keys=True) + chr(10),
        encoding='utf-8', newline=chr(10))
    print(f'top shapes: scripts={len(paths)} '
          f'statements={payload["source"]["statements"]}')
    return 0


def extract_registrations(discovery_path, out_path):
    """独立提取：逐脚本注册点（按效果聚合，只读源码）。"""
    discovery = json.loads(pathlib.Path(discovery_path).read_text('utf-8'))
    paths = discovery.get('paths')
    if paths is None:
        paths = sorted({p for fam in discovery['families'].values()
                        for p in fam['paths']})
    paths = sorted(paths)
    facts = {}
    started = time.monotonic()
    with zipfile.ZipFile(ZIP) as archive:
        loader = lambda path: archive.read(path).decode('utf-8')
        index = source_cache.SourceIndex(loader)
        for done, path in enumerate(paths, 1):
            src = index.text(path)
            ast = lua_parse_stmt.parse(src)   # 一次解析，两个提取器共用
            effects = slice_effects.effect_facts(src, path, loader, index,
                                                 ast=ast)
            facts[path] = slice_registrations.by_effect(
                slice_registrations.registrations(src, ast=ast),
                slice_registrations.identities(effects))
            if done == 1 or done % 200 == 0 or done == len(paths):
                print(f'progress {done}/{len(paths)} '
                      f'{time.monotonic() - started:.1f}s', flush=True)
    payload = {'schema': 'second-impl-registrations-extract-v1',
               'source': {'zip_sha256': hashlib.sha256(
                   pathlib.Path(ZIP).read_bytes()).hexdigest(),
                   'scripts': len(paths),
                   'registrations': sum(len(v) for g in facts.values()
                                        for v in g.values())},
               'facts': facts}
    pathlib.Path(out_path).write_text(
        json.dumps(payload, ensure_ascii=False, sort_keys=True) + chr(10),
        encoding='utf-8', newline=chr(10))
    print(f'registrations extract: scripts={len(paths)} '
          f'regs={payload["source"]["registrations"]}')
    return 0


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) < 2:
        print(__doc__)
        return 2
    if argv[0] == 'endpoints':
        return extract_endpoints(argv[1], argv[2])
    if argv[0] == 'binding':
        return extract_binding(argv[1], argv[2])
    if argv[0] == 'literals':
        return extract_literals(argv[1], argv[2])
    if argv[0] == 'top-shapes':
        return extract_top_shapes(argv[1], argv[2])
    if argv[0] == 'registrations':
        return extract_registrations(argv[1], argv[2])
    return extract(argv[0], argv[1])


if __name__ == '__main__':
    sys.exit(main())
