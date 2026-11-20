# -*- coding: utf-8 -*-
"""verify_gfamily_inventory — G-dynamic / G-review 全量清单独立重算（零生产导入）。

只读冻结输入（script.zip、V2 库、冻结总账、原语合同），逐实例重算两族全部
位点并按「源码形状」分类，与清单文件逐字段比对，exit 0=清单成立。
清单不是设计、不是闭合证据：只说清形状、数量与终点是否在合同内。
"""
import argparse
import hashlib
import json
import pathlib
import re
import sqlite3
import sys
import zipfile

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ZIP = pathlib.Path('D:/software/MDPro3/Data/script.zip')
DB = ROOT / '_out/v2.sqlite3'
LEDGER = (ROOT / '_out/completeness_fix_f40264b/node_ledger.jsonl',
          ROOT / '_out/completeness_final/node_ledger.jsonl')
CONTRACT = HERE / 'closure_contract/primitive_contract.json'
INVENTORY = HERE / 'gfamily-inventory-v1.json'
FAMILIES = ('G-dynamic', 'G-review')
SECTIONS = ('engine_endpoints', 'lib_domain_functions', 'lib_refs_non_domain',
            'lua_std_primitives')


def sha_file(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest()


def resolve_ledger():
    pin = json.loads((pathlib.Path(LEDGER[0]).parent / 'artifact_manifest.json')
                     .read_text(encoding='utf-8'))['node_ledger.jsonl']
    for cand in LEDGER:
        if cand.is_file() and sha_file(cand) == pin:
            return cand
    raise SystemExit('ledger_artifact_missing')


def contract_methods():
    prim = json.loads(CONTRACT.read_text(encoding='utf-8'))
    out = set()
    for section in SECTIONS:
        for entry in prim.get(section, []):
            sig = entry.get('sig') or ''
            head = sig.split('(')[0]
            out.add(head.split('.')[-1].split(':')[-1])
    return out


def node_at(doc, ptr):
    cur = doc
    for tok in ptr.lstrip('/').split('/'):
        tok = tok.replace('~1', '/').replace('~0', '~')
        cur = cur[int(tok)] if isinstance(cur, list) else cur[tok]
    return cur


def shape_of(callee, family):
    kind = (callee or {}).get('node')
    if family == 'G-review':
        return f'review:{callee.get("name")}'
    if kind == 'Call':
        inner = (callee.get('callee') or {})
        return f'call_of_call:{inner.get("name")}'
    if kind == 'DynIndex':
        return 'dynindex_call'
    return f'other:{kind}'


def scan():
    methods = contract_methods()
    con = sqlite3.connect(f'file:{DB}?mode=ro', uri=True)
    docs, source = {}, {}
    shapes = {family: {} for family in FAMILIES}
    cards = {family: set() for family in FAMILIES}
    keys = {family: [] for family in FAMILIES}
    dynindex = []
    with open(resolve_ledger(), encoding='utf-8') as stream:
        for line in stream:
            if 'G-dynamic' not in line and 'G-review' not in line:
                continue
            row = json.loads(line)
            for inst in row.get('translation') or []:
                family = inst.get('gap_id')
                if family not in FAMILIES:
                    continue
                if inst.get('status') not in ('gap', 'unproven'):
                    continue
                path, ptr = row['path'], row['ptr']
                if path not in docs:
                    docs[path] = json.loads(con.execute(
                        'select json from v2_script where path=?',
                        (path,)).fetchone()[0])
                    source[path] = zipfile.ZipFile(ZIP).read(path).decode(
                        'utf-8')
                node = node_at(docs[path], ptr)
                shape = shape_of((node or {}).get('callee') or {}, family)
                shapes[family][shape] = shapes[family].get(shape, 0) + 1
                cards[family].add(path)
                keys[family].append(inst['id'])
                if shape == 'dynindex_call':
                    dynindex.append({'path': path, 'ptr': ptr})
    return {'methods': methods, 'shapes': shapes, 'cards': cards,
            'keys': keys, 'dynindex': dynindex, 'sources': source}


def helper_facts(name, source, method_set):
    """函数工厂事实：定义位置 + 体首是否 `return function` + 是否在合同内。"""
    lines = source.splitlines()
    for i, text in enumerate(lines, 1):
        if text.startswith(f'function Auxiliary.{name}('):
            body = '\n'.join(lines[i - 1:i + 1])
            return {'line': i,
                    'returns_function': bool(re.search(
                        rf'function Auxiliary\.{name}\([^)]*\)\s*\n\s*return'
                        r'\s+function', body)),
                    'in_contract': name in method_set}
    return {'line': None, 'returns_function': False,
            'in_contract': name in method_set}


def build():
    facts = scan()
    out = {'schema': 'gfamily-inventory-v1', 'families': {},
           'inputs': {'lua_zip_sha256': sha_file(ZIP),
                      'ledger_sha256': sha_file(resolve_ledger()),
                      'v2_sha256': sha_file(DB)}}
    for family in FAMILIES:
        entry = {'sites': sum(facts['shapes'][family].values()),
                 'cards': len(facts['cards'][family]),
                 'shapes': dict(sorted(facts['shapes'][family].items())),
                 'keys_sha256': hashlib.sha256(
                     '\n'.join(sorted(facts['keys'][family])).encode(
                         'utf-8')).hexdigest()}
        if family == 'G-dynamic':
            entry['helpers'] = {}
            for shape in sorted(entry['shapes']):
                if not shape.startswith('call_of_call:'):
                    continue
                name = shape.split(':', 1)[1]
                path = ('script/utility.lua' if name == 'NecroValleyFilter'
                        else 'script/procedure.lua')
                entry['helpers'][name] = dict(
                    helper_facts(name, facts['sources'][path],
                                 facts['methods']),
                    path=path, shape_sites=entry['shapes'][shape])
            entry['dynindex_sites'] = sorted(
                facts['dynindex'], key=lambda row: (row['path'], row['ptr']))
        else:
            entry['endpoints'] = {
                shape.split(':', 1)[1]: {
                    'in_contract': shape.split(':', 1)[1] in facts['methods'],
                    'sites': count}
                for shape, count in sorted(entry['shapes'].items())}
        out['families'][family] = entry
    return out


def compare(want, got, path=''):
    """逐键递归比较冻结点与重算点，给出全部差异位置。"""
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
        INVENTORY.write_text(json.dumps(fresh, ensure_ascii=False,
                                        sort_keys=True, indent=1) + '\n',
                             encoding='utf-8', newline='\n')
        print('wrote', INVENTORY.name)
        return 0
    want = json.loads(INVENTORY.read_text(encoding='utf-8'))
    failures = compare(want, fresh)
    for family, entry in fresh['families'].items():
        print(f'{family}: sites={entry["sites"]} cards={entry["cards"]} '
              f'shapes={entry["shapes"]}')
    print(f'gfamily: failures={failures[:3] or "none"} '
          f'count={len(failures)}')
    return 1 if failures else 0


if __name__ == '__main__':
    sys.exit(main())
