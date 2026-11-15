# -*- coding: utf-8 -*-
"""verify_contract_gap — 合同外方法面的独立重算（零生产导入）。

口径（与探测批 s4_coverage 的 contract_gap 相同，写在此处以固定判据）：
  接收者字面名为 aux/Auxiliary/bit 的调用（Call 的 callee.obj 或 Invoke 的
  obj），其方法名不在冻结原语合同的方法集合内 → 记为「合同外方法」。
  方法集合=四节终点的 method_of(sig)（取最后一段）。

产出：合同外方法数、涉及卡片去重数、每方法卡数、以及卡片集合摘要；
与 `contract-gap-v1.json` 逐字段比对，exit 0=清单成立。
这是**缺口面测量**，不是闭合判据，也不改合同。
"""
import argparse
import hashlib
import json
import pathlib
import sqlite3
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DB = ROOT / '_out/v2.sqlite3'
CONTRACT = HERE / 'closure_contract/primitive_contract.json'
ARTIFACT = HERE / 'contract-gap-v1.json'
RECEIVERS = ('aux', 'Auxiliary', 'bit')
SECTIONS = ('engine_endpoints', 'lib_domain_functions', 'lib_refs_non_domain',
            'lua_std_primitives')
LIBS = {'script/utility.lua', 'script/procedure.lua', 'script/constant.lua'}


def sha_file(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest()


def method_of(sig):
    name = sig.split('(')[0]
    for sep in (':', '.'):
        if sep in name:
            return name.rsplit(sep, 1)[-1]
    return name


def contract_methods():
    prim = json.loads(CONTRACT.read_text(encoding='utf-8'))
    return {method_of(entry['sig'])
            for section in SECTIONS for entry in prim.get(section, [])}


def unresolved(blob, methods):
    """V2 文档里接收者为 aux/Auxiliary/bit 的合同外方法名集合。"""
    found = set()
    stack = [json.loads(blob)]
    while stack:
        node = stack.pop()
        if isinstance(node, dict):
            kind = node.get('node')
            if kind in ('Call', 'Invoke'):
                callee = node.get('callee') or {}
                obj = callee.get('obj') if kind == 'Call' else node.get('obj')
                method = (node.get('method') if kind == 'Invoke'
                          else callee.get('name'))
                if (isinstance(obj, dict) and obj.get('node') == 'Name'
                        and obj.get('id') in RECEIVERS and method
                        and method not in methods):
                    found.add(method)
            stack.extend(node.values())
        elif isinstance(node, list):
            stack.extend(node)
    return found


def build():
    methods = contract_methods()
    con = sqlite3.connect(f'file:{DB}?mode=ro', uri=True)
    by_method, cards = {}, set()
    for path, blob in con.execute('SELECT path, json FROM v2_script'):
        if path in LIBS:
            continue
        hit = unresolved(blob, methods)
        for method in hit:
            by_method.setdefault(method, set()).add(path)
        cards |= hit
    total_cards = sum(1 for _p, in con.execute('SELECT path FROM v2_script')
                      if _p not in LIBS)
    gap_cards = set()
    for paths in by_method.values():
        gap_cards |= paths
    return {'schema': 'contract-gap-v1',
            'criterion': 'receiver in (aux, Auxiliary, bit) and method not in '
                         'the frozen contract method set; cards exclude the '
                         'three public libraries',
            'inputs': {'v2_sha256': sha_file(DB),
                       'contract_sha256': sha_file(CONTRACT)},
            'universe_cards': total_cards,
            'methods': len(by_method),
            'cards_any': len(gap_cards),
            'cards_by_method': {m: len(p) for m, p in by_method.items()},
            'cards_sha256': hashlib.sha256(
                '\n'.join(sorted(gap_cards)).encode('utf-8')).hexdigest(),
            'top_cards_by_method': [[m, len(p)] for m, p in sorted(
                by_method.items(), key=lambda kv: (-len(kv[1]), kv[0]))[:10]]}


def compare(want, got, path=''):
    if isinstance(want, dict) and isinstance(got, dict):
        out = [f'{path}: keys'] if set(want) != set(got) else []
        for key in sorted(set(want) & set(got)):
            out.extend(compare(want[key], got[key], f'{path}/{key}'))
        return out
    return [] if want == got else [f'{path}: {want!r} != {got!r}']


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args(argv)
    fresh = build()
    if args.write:
        ARTIFACT.write_text(json.dumps(fresh, ensure_ascii=False,
                                       sort_keys=True, indent=1) + '\n',
                            encoding='utf-8', newline='\n')
        print('wrote', ARTIFACT.name)
        return 0
    want = json.loads(ARTIFACT.read_text(encoding='utf-8'))
    failures = compare(want, fresh)
    print(f'contract-gap: methods={fresh["methods"]} '
          f'cards_any={fresh["cards_any"]} '
          f'universe={fresh["universe_cards"]} '
          f'failures={failures[:3] or "none"} count={len(failures)}')
    return 1 if failures else 0


if __name__ == '__main__':
    sys.exit(main())
