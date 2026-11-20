# -*- coding: utf-8 -*-
"""contract_domain_reconcile — 1,027 / 167 两套「合同外方法」口径对账（只读）。

- 1,027：逐实例账本中「同指针只有 O-REPR-STRUCT」且方法不在合同方法集；
- 167：V2 文档中接收者为 aux/Auxiliary/bit 且方法不在合同（contract-gap-v1）。
本片只解释口径差，不判定合同是否应扩，不改合同/账本/交付/生产代码。
"""
import argparse
import collections
import json
import pathlib
import zipfile

from . import correspondence_map
from .correspondence_source import constant_names

SECTIONS = ('engine_endpoints', 'lib_domain_functions', 'lib_refs_non_domain',
            'lua_std_primitives')
RECEIVERS = ('aux', 'Auxiliary', 'bit')
LIBS = {'script/utility.lua', 'script/procedure.lua', 'script/constant.lua'}


def method_of(sig):
    name = sig.split('(')[0]
    for sep in (':', '.'):
        if sep in name:
            return name.rsplit(sep, 1)[-1]
    return name


def contract_methods(path):
    prim = json.loads(pathlib.Path(path).read_text(encoding='utf-8'))
    return {method_of(entry['sig']) for section in SECTIONS
            for entry in prim.get(section, [])}


def structure_only(instances_path):
    rows = collections.defaultdict(list)
    with open(instances_path, encoding='utf-8') as stream:
        for line in stream:
            row = json.loads(line)
            if row['verdict'] == 'record_same_ptr' and tuple(
                    row.get('other_obligations') or ()) == ('O-REPR-STRUCT',):
                rows[row['path']].append(row['ptr'])
    return rows


def _scan(rows, zip_path, methods, totals, a, a_cards, b, b_cards, b_ptrs):
    archive = zipfile.ZipFile(zip_path)
    consts = constant_names(archive.read('script/constant.lua').decode(
        'utf-8', errors='replace'))
    for path in sorted(rows):
        mapped = correspondence_map.map_tree(
            archive.read(path).decode('utf-8', errors='replace'), consts)
        calls = {call['ptr']: call for call in mapped['calls']}
        totals['scripts'] += 1
        if path not in LIBS:
            for call in mapped['calls']:
                name = call.get('method')
                if name in methods or call.get('receiver') not in RECEIVERS:
                    continue
                b[name] += 1
                b_cards[name].add(path)
                b_ptrs[name].append((path, call['ptr']))
        for ptr in rows[path]:
            totals['structure_only_instances'] += 1
            call = calls.get(ptr)
            if call is None:
                totals['unjoined'] += 1
                continue
            name = call.get('method')
            if name not in methods:
                a[name] += 1
                a_cards[name].add(path)


def _explain(only_aux, b_ptrs, instances_path, totals):
    wanted = {(path, ptr) for name in only_aux for path, ptr in b_ptrs[name]}
    seen = collections.defaultdict(set)
    if wanted:
        with open(instances_path, encoding='utf-8') as stream:
            for line in stream:
                row = json.loads(line)
                key = (row['path'], row['ptr'])
                if key in wanted:
                    seen[key].add((row['obligation'], row['verdict']))
    out = {}
    for name in only_aux:
        ptrs = b_ptrs[name]
        sets = collections.Counter()
        identity = 0
        for path, ptr in ptrs:
            items = seen.get((path, ptr)) or set()
            if any(item[0] == 'O-IDENT' for item in items):
                identity += 1
            sets[tuple(sorted(items))] += 1
        out[name] = {'call_ptrs': len(ptrs),
                     'ptrs_with_identity_record': identity,
                     'top_obligation_sets': [
                         [list(key), count] for key, count in
                         sets.most_common(3)]}
    totals['only_aux_explained'] = out


def run(instances_path, zip_path, contract_path, gap_path, out_dir):
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    methods = contract_methods(contract_path)
    rows = structure_only(instances_path)
    totals = collections.Counter({'contract_methods': len(methods)})
    a, a_cards = collections.Counter(), collections.defaultdict(set)
    b, b_cards = collections.Counter(), collections.defaultdict(set)
    b_ptrs = collections.defaultdict(list)
    _scan(rows, zip_path, methods, totals, a, a_cards, b, b_cards, b_ptrs)
    a_named = set(a) - {None}
    b_set = set(b)
    only_aux = sorted(b_set - a_named)
    _explain(only_aux, b_ptrs, instances_path, totals)
    gap = json.loads(pathlib.Path(gap_path).read_text(encoding='utf-8'))
    gap_methods = set(gap['cards_by_method'])
    a_card_set = set().union(*a_cards.values()) if a_cards else set()
    b_card_set = set().union(*b_cards.values()) if b_cards else set()
    payload = {
        'inputs': {'instances': str(instances_path), 'zip': str(zip_path),
                   'contract': str(contract_path), 'contract_gap': str(gap_path)},
        'definitions': {
            'structure_only': 'instances.jsonl verdict==record_same_ptr and '
                              "other_obligations==['O-REPR-STRUCT']",
            'aux_receiver': 'call receiver in (aux, Auxiliary, bit); '
                            'card scripts only (three libraries excluded)',
            'contract_method_set': 'method_of(sig) over four primitive sections',
        },
        'totals': dict(sorted(totals.items())),
        'structure_only': {
            'entries': len(a), 'named': len(a_named), 'none_pseudo': a.get(None, 0),
            'instances': sum(a.values()), 'cards': len(a_card_set),
            'top': [[name, count] for name, count in a.most_common(10)]},
        'aux_receiver': {
            'methods': len(b), 'cards': len(b_card_set),
            'instances': sum(b.values()),
            'matches_contract_gap': (b_set == gap_methods and
                                     len(b_card_set) == gap['cards_any']),
            'contract_gap_methods': len(gap_methods),
            'contract_gap_cards': gap['cards_any']},
        'overlap': {
            'both': len(b_set & a_named),
            'only_aux': only_aux,
            'only_structure_named': len(a_named - b_set),
            'only_aux_explained': totals.pop('only_aux_explained')},
        'all_call_context': {
            'source': 'second-impl-endpoints-v1.md (35-entry contract)',
            'out_of_contract_names': 4862, 'out_of_contract_sites': 388070,
            'note': 'different denominator (all calls, not only record_same_ptr)'}}
    (out / 'summary.json').write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')
    return payload


def main(argv=None):
    parser = argparse.ArgumentParser(description='合同外方法口径对账')
    parser.add_argument('--instances', required=True)
    parser.add_argument('--zip', default='D:/software/MDPro3/Data/script.zip')
    parser.add_argument('--contract',
                        default='script_model/docs/wire/closure_contract/'
                                'primitive_contract.json')
    parser.add_argument('--gap',
                        default='script_model/docs/wire/contract-gap-v1.json')
    parser.add_argument('--out', required=True)
    args = parser.parse_args(argv)
    summary = run(args.instances, args.zip, args.contract, args.gap, args.out)
    print(json.dumps({key: summary[key] for key in
                      ('totals', 'structure_only', 'aux_receiver', 'overlap')},
                     ensure_ascii=False, sort_keys=True))


if __name__ == '__main__':
    main()
