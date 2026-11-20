# -*- coding: utf-8 -*-
"""slice_discover — 用独立提取端在固定源码集上认定校准切片的成员集合。

输入只有两样：固定 zip 的 Lua 原文、冻结合同文件（primitive 合同用于判定
「合同外方法」）。不读生产 V2/records/ledger，也不读既有清单工件。

输出（写入 artifacts）：
- 每个形状的**路径集合**与位点数；
- 两族的路径集合、去重交集与并集，以及交集逐卡明细；
- 每族位点键的 sha256（键 = 路径 + 行号 + 位点序号 + 调用文本）。

集合口径说明在此一次性写清：族内位点可以同卡多枚，两族位点会落在同一张卡上，
所以「并集卡数」与「两族卡数相加」不是一回事；本模块只报实测集合。
"""
import hashlib
import json
import pathlib
import sys
import zipfile

from . import slice_sites

HERE = pathlib.Path(__file__).resolve().parent
CONTRACT = HERE.parent / 'closure_contract'
DYNAMIC_SHAPES = ('call_of_call', 'index_call')


def contract_methods(rules_path=CONTRACT / 'primitive_contract.json'):
    """合同 primitive 已声明的方法名集合（只读合同文件，不读生产代码）。"""
    data = json.loads(pathlib.Path(rules_path).read_text(encoding='utf-8'))
    names = set()
    for section in ('engine_endpoints', 'lib_domain_functions',
                    'lib_refs_non_domain', 'lua_std_primitives'):
        for entry in data.get(section, []):
            sig = entry.get('sig', '')
            head = sig.split('(')[0]
            for sep in (':', '.'):
                if sep in head:
                    head = head.rsplit(sep, 1)[-1]
            if head:
                names.add(head)
    return names


def scan(zip_path, wanted=None):
    """扫固定源码集 → 逐脚本切片位点。"""
    out = {}
    with zipfile.ZipFile(zip_path) as archive:
        names = sorted(n for n in archive.namelist() if n.endswith('.lua'))
        for name in names:
            src = archive.read(name).decode('utf-8')
            sites = slice_sites.sites_of(src)
            out[name] = sites
    return out


def _key(path, index, site):
    raw = '|'.join([path, str(site['line']), str(index),
                    (site.get('call_text') or '').replace('\n', ' ')])
    return raw


def families(per_script, contract):
    """→ {'G-dynamic': {...}, 'G-review': {...}}：路径集、位点键集与计数。"""
    review_methods = {'RDComplete', 'CalculateDamage'}
    dynamic = {}
    review = {}
    for path, sites in sorted(per_script.items()):
        for index, site in enumerate(sites):
            key = _key(path, index, site)
            if site['shape'] in DYNAMIC_SHAPES:
                dynamic.setdefault(path, []).append(dict(site, key=key))
            elif site['shape'] in ('field_call', 'method_call'):
                method = site.get('method') or ''
                receiver = site.get('receiver') or ''
                if receiver != 'Duel' or method not in review_methods:
                    continue
                review.setdefault(path, []).append(
                    dict(site, key=key, in_contract=method in contract))
    return {'G-dynamic': dynamic, 'G-review': review}


def summarize(per_script, contract):
    fams = families(per_script, contract)
    summary = {}
    for name, rows in fams.items():
        keys = sorted(key for sites in rows.values() for key in
                      (s['key'] for s in sites))
        shapes = {}
        for sites in rows.values():
            for site in sites:
                shapes[site['shape']] = shapes.get(site['shape'], 0) + 1
        summary[name] = {
            'paths': sorted(rows),
            'cards': len(rows),
            'sites': len(keys),
            'shapes': dict(sorted(shapes.items())),
            'paths_sha256': hashlib.sha256(
                '\n'.join(sorted(rows)).encode('utf-8')).hexdigest(),
            'sites_sha256': hashlib.sha256(
                '\n'.join(keys).encode('utf-8')).hexdigest(),
        }
    both = sorted(set(fams['G-dynamic']) & set(fams['G-review']))
    union = sorted(set(fams['G-dynamic']) | set(fams['G-review']))
    summary['intersection'] = {
        'cards': len(both),
        'paths': both,
        'union_cards': len(union),
        'dynamic_only': len(set(fams['G-dynamic']) - set(fams['G-review'])),
        'review_only': len(set(fams['G-review']) - set(fams['G-dynamic'])),
    }
    return summary, fams


def family_cards(fams, name):
    return {path: [s['key'] for s in sites] for path, sites in
            fams[name].items()}


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    zip_path = argv[0] if argv else 'D:/software/MDPro3/Data/script.zip'
    out_path = pathlib.Path(argv[1]) if len(argv) > 1 else None
    contract = contract_methods()
    per_script = scan(zip_path)
    summary, _fams = summarize(per_script, contract)
    payload = {'schema': 'second-impl-slice-discovery-v1',
               'source': {'zip_sha256': hashlib.sha256(
                   pathlib.Path(zip_path).read_bytes()).hexdigest(),
                   'scripts': len(per_script)},
               'families': summary}
    text = json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=1)
    if out_path:
        out_path.write_text(text + '\n', encoding='utf-8', newline='\n')
    print(text[:1500])
    return 0


if __name__ == '__main__':
    sys.exit(main())
