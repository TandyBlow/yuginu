# -*- coding: utf-8 -*-
"""closure_run — 装配：Ω 实例分派构造器 → records/cards/run 三件产物。

判据守恒：认领集 ⊆ Ω 且与未认领集互斥；折叠 root/domain；run 用稳定投影
口径（source_db 仅 provenance）。产物写出为递归键序 JSONL。
"""
import hashlib
import json
import pathlib
import zipfile

from . import (closure_actions, closure_declarations, closure_deps,
               closure_fidelity, closure_fidelity_v2, closure_handlers,
               closure_identity, closure_inputs, closure_lifecycle,
               closure_rules, closure_structure, closure_v2)

ZIP = 'D:/software/MDPro3/Data/script.zip'
LUA_NAMES = {f'script/c{n}.lua': [f'c{n}.initial_effect'] for n in
             (11125718, 18724123, 64342551, 26439287, 68018709, 18325492,
              64892035, 16229315)}


def _extra_names(path):
    return {'script/c18325492.lua': ['c18325492.valcon'],
            'script/c16229315.lua': ['c16229315.cost', 'c16229315.target',
                                     'c16229315.operation'],
            'script/c64342551.lua': ['c64342551.dircon'],
            'script/c18724123.lua': ['c18724123.con'],
            'script/c64892035.lua': ['c64892035.atklimit'],
            'script/utility.lua': list(closure_inputs.DOMAIN_FNS),
            'script/c11125718.lua': [], 'script/c26439287.lua': [],
            'script/c68018709.lua': []}[path]


def _lua_src(path):
    return closure_fidelity.read_zip_lua(path)


def _roster_sha():
    import hashlib
    path = closure_inputs.CONTRACT / 'domain_roster.jsonl'
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _dispatch(row, rules, rows, versions):
    node = closure_v2.try_node(row['path'], row['ptr'])
    builders = []
    for inst in row['translation']:
        if inst['status'] not in ('gap', 'unproven'):
            continue
        ob = inst['obligation']
        if ob == 'O-REPR-STRUCT':
            builders.append(closure_structure.build(row, versions))
        elif ob == 'O-IDENT':
            builders.append(closure_identity.build(row, rules, versions))
        elif ob == 'O-DEP':
            builders.append(closure_deps.build(row, rules, versions))
        elif ob == 'O-DECL-ATTR':
            builders.append(closure_declarations.decl_slot(
                row, node, rules, versions))
        elif ob == 'O-TRIGGER':
            builders.append(closure_declarations.code_slot(
                row, node, rows, rules, versions))
        elif ob == 'O-LIMIT':
            builders.append(closure_declarations.limit_slot(
                row, node, rules, versions))
        elif ob == 'O-DURATION':
            builders.append(closure_declarations.duration_slot(
                row, node, rules, versions))
        elif ob in ('O-CONDITION', 'O-COST', 'O-TARGET', 'O-OPERATION'):
            builders.append(closure_handlers.handler_or_value(
                row, node, rules, versions))
        elif ob == 'O-REG':
            builders.append(closure_lifecycle.build(row, rows, versions))
        elif ob == 'O-ACTION':
            row_with_node = dict(row)
            row_with_node['_node'] = node
            builders.append(closure_actions.build(row_with_node, versions))
        elif ob == 'O-FIDELITY':
            scope = LUA_NAMES.get(row['path'], []) + _extra_names(
                row['path'])
            payload = closure_fidelity_v2.report(_lua_src(row['path']),
                                              closure_v2.doc(row['path']),
                                              scope)
            builders.append(None if payload is None else {
                'id': inst['id'], 'obligation': 'O-FIDELITY',
                'claim': 'translated', 'basis_id': None,
                'representations': [{'kind': 'fidelity_report',
                                     'artifact': 'closure', 'identity':
                                     {'path': row['path'], 'function': None,
                                      'script_sha256':
                                      row['source_sha256']},
                                     'payload': payload}],
                'evidence': {'source_ptr': row['ptr'],
                             'source_sha256': row['source_sha256'],
                             'target_refs': []},
                'deps': [], 'contract_versions': versions})
    return [b for b in builders if b]


def run(out_dir):
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    contract = closure_inputs.load_contract()
    rules = closure_rules.Rules(contract)
    closure_deps.bind(rules)
    closure_actions.bind(rules)
    from . import closure_identity as _ci
    _ci.STD_NAMES = {e['sig'].split('(')[0] for e in
                     rules.primitives.get('lua_std_primitives', [])}
    omega, base, edges, _cls, base_rows = closure_inputs.load_roster()
    rows = closure_inputs.load_ledger_rows()
    closure_inputs.universe_check(omega, base, rows)
    versions = {'criteria': rules.criteria['version'],
                'primitives': rules.primitives['version'],
                'fields': rules.fields['version'],
                'roster_sha256': _roster_sha()}
    records = {}
    for key, row in sorted(rows.items()):
        for record in _dispatch(row, rules, rows, versions):
            if record['id'] in records:
                raise ValueError(f'duplicate_claim: {record["id"]}')
            records[record['id']] = record
    unclaimed = sorted(omega - set(records))
    invented = sorted(set(records) - omega)
    if invented:
        raise ValueError(f'invented_keys: {invented[:3]}')
    lines = [json.dumps(records[k], ensure_ascii=False, sort_keys=True)
             for k in sorted(records)]
    (out / 'closure_records.jsonl').write_text(
        '\n'.join(lines) + ('\n' if lines else ''), encoding='utf-8',
        newline='\n')
    from . import closure_fold
    cards = closure_fold.fold(records, omega, base,
                               edges, base_rows)
    (out / 'closure_cards.jsonl').write_text(
        '\n'.join(json.dumps(c, ensure_ascii=False, sort_keys=True)
                  for c in cards) + '\n', encoding='utf-8', newline='\n')
    run_json = {'schema': 'closure-run-v1',
                'contract_versions': versions,
                'request': closure_inputs.REQUEST,
                'counts': {'root_cards': len(closure_inputs.REQUEST),
                           'root_total': len(base) + len(omega)
                           - _domain_count(omega),
                           'root_open': len(omega) - _domain_count(omega),
                           'root_base': len(base),
                           'domain_keys': _domain_count(omega),
                           'claimed': len(records),
                           'unclaimed': len(unclaimed),
                           'cards_closed':
                           sum(1 for c in cards if c['scope'] == 'root'
                               and c['translation_status'] == 'closed'),
                           'cards_gap_listed':
                           sum(1 for c in cards if c['scope'] == 'root'
                               and c['translation_status'] == 'gap_listed'),
                           'cards_audit_failed': 0}}
    (out / 'closure_run.json').write_text(
        json.dumps(run_json, ensure_ascii=False, sort_keys=True, indent=1)
        + '\n', encoding='utf-8', newline='\n')
    print(f'records={len(records)} unclaimed={len(unclaimed)} '
          f'closed={run_json["counts"]["cards_closed"]}')
    if unclaimed:
        print('unclaimed sample:', unclaimed[:5])
    return 0 if not unclaimed else 1


def _domain_count(omega):
    return sum(1 for k in omega if k.startswith('script/utility.lua'))
