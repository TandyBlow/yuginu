# -*- coding: utf-8 -*-
"""verify_closure_rows — 键守恒互斥分割与 deps/base 对账（独立，零生产导入）。

C（认领集）与 U（未认领集）是 Ω=R_open∪D_open 的互斥分割且 |U|=0；
认领键不得落入 R_base；deps instance 键 ∈ Ω；base_verified 与 roster
root_base 逐条对账。exit 0=全部成立。
"""
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
CONTRACT = HERE / 'closure_contract'
V8 = HERE / 'export_v8/atoms.jsonl'
OUT = HERE.parents[1] / '_out/closure_pilot_p1'


def _base_failures(card, base_rows, exemptions, atoms):
    out = []
    if len(card['base_verified']) != sum(
            1 for b in base_rows if b.startswith(card['path'] + '#')):
        out.append(f'base_count@{card["path"]}')
    for item in card['base_verified']:
        row = base_rows.get(item['id'])
        if row is None:
            out.append(f'base_unknown@{item["id"]}')
            continue
        kind = ('atom_ref'
                if row.get('existing_evidence') ==
                'atom_ref' else 'exemption')
        if item.get('kind') != kind or item.get('verdict') != 'pass':
            out.append(f'base_kind@{item["id"]}')
        if kind == 'exemption':
            if (item.get('basis_id') != row.get('basis_id')
                    or item.get('basis_id') not in exemptions
                    or item.get('ledger_basis')
                    != row.get('ledger_basis')):
                out.append(f'base_exemption@{item["id"]}')
            continue
        atom = atoms.get((row['path'], item['id'].split('#')[1]))
        ident = item.get('atom') or {}
        if atom is None or ident != {'path': atom['path'],
                                     'function': atom['function'],
                                     'script_sha256':
                                     atom['script_sha256']}:
            out.append(f'base_atom@{item["id"]}')
    return out


def load(path):
    return json.loads(pathlib.Path(path).read_text(encoding='utf-8'))


def jsonl(path):
    return [json.loads(l) for l in pathlib.Path(path).read_text(
        encoding='utf-8').splitlines() if l]


def main(out_dir=OUT):
    from verify_closure_contract import validate
    failures = list(validate(out_dir))
    omega, base, edges, base_rows = set(), set(), {}, {}
    for row in jsonl(CONTRACT / 'domain_roster.jsonl'):
        sec = row.get('section')
        if sec == 'key':
            omega.add(row['id'])
        elif sec == 'root_base':
            base.add(row['id'])
            base_rows[row['id']] = row
        elif sec == 'edge':
            edges[row['edge']] = row
    criteria = load(CONTRACT / 'criteria.json')
    exemptions = {e['basis_id'] for e in criteria['exemptions']}
    atoms = {(a['path'], a['site']): a for a in jsonl(V8)}
    records = jsonl(pathlib.Path(out_dir) / 'closure_records.jsonl')
    cards = jsonl(pathlib.Path(out_dir) / 'closure_cards.jsonl')
    claimed = [r['id'] for r in records]
    if len(set(claimed)) != len(claimed):
        failures.append('duplicate_claim')
    cset = set(claimed)
    if not cset <= omega:
        failures.append(f'invented_keys: {sorted(cset - omega)[:2]}')
    if cset & base:
        failures.append('claimed_base_keys')
    unclaimed = omega - cset
    if unclaimed:
        failures.append(f'unclaimed_nonzero: {sorted(unclaimed)[:3]}')
    for r in records:
        for dep in r.get('deps', []):
            if dep['kind'] == 'instance' and dep.get('key') not in omega:
                failures.append(f'dep_out_of_omega@{r["id"]}')
            if dep['kind'] == 'function_domain' and not dep.get(
                    'domain_ref', {}).get('domain_id'):
                failures.append(f'domain_dep_missing_ref@{r["id"]}')
        if r.get('claim') == 'not_applicable' and not r.get('basis_id'):
            failures.append(f'exemption_without_basis@{r["id"]}')
    root_cards = [c for c in cards if c['scope'] == 'root']
    domain_cards = [c for c in cards if c['scope'] == 'domain']
    if len(root_cards) != 8 or len(domain_cards) != 4:
        failures.append('card_row_shape')
    claimed_by_path = {}
    for k in cset:
        claimed_by_path[k.split('#')[0]] = claimed_by_path.get(
            k.split('#')[0], 0) + 1
    for c in root_cards:
        if c['claimed'] != claimed_by_path.get(c['path'], 0) \
                or c['unclaimed'] != 0:
            failures.append(f'fold_mismatch@{c["path"]}')
        failures.extend(_base_failures(
            c, base_rows, exemptions, atoms))
    dom_keys = {}
    for k in omega:
        if k.startswith('script/utility.lua#'):
            fn = k.split('#')[1].split('/')[2]
            dom_keys[fn] = dom_keys.get(fn, 0) + 1
    for c in domain_cards:
        if c['instances_total'] != dom_keys.get(c['domain_id']) \
                or c['claimed'] != c['instances_total']:
            failures.append(f'domain_fold_mismatch@{c["domain_id"]}')
    print(f'rows: omega={len(omega)} base={len(base)} claimed={len(cset)} '
          f'unclaimed={len(unclaimed)} failures={failures or "none"}')
    return 1 if failures else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else OUT))
