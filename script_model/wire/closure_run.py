# -*- coding: utf-8 -*-
"""closure_run — 装配：Ω 实例分派构造器 → records/cards/run 三件产物。

判据守恒：认领集 ⊆ Ω 且与未认领集互斥；折叠 root/domain；run 用稳定投影
口径（source_db 仅 provenance）。产物写出为递归键序 JSONL。
"""
import json
import pathlib

from . import (closure_actions, closure_declarations, closure_deps,
               closure_fidelity, closure_fidelity_v2, closure_fold,
               closure_handlers, closure_identity, closure_inputs,
               closure_lifecycle, closure_rules, closure_runmeta,
               closure_structure, closure_v2)

def _scope_names(path):
    """R 全卡=该脚本全部函数；域文件=四个域函数（整库保真不在本轮）。"""
    if path == 'script/utility.lua':
        return list(closure_inputs.DOMAIN_FNS)
    return sorted(closure_v2.doc(path).get('functions', {}))


def _lua_src(path):
    return closure_fidelity.read_zip_lua(path)


def _roster_sha():
    path = closure_inputs.CONTRACT / 'domain_roster.jsonl'
    return closure_runmeta._sha(path)


def _record(inst_id, obligation, reps, row, deps, versions):
    return {'id': inst_id, 'obligation': obligation, 'claim': 'translated',
            'basis_id': None, 'representations': reps,
            'evidence': {'source_ptr': row['ptr'],
                         'source_sha256': row['source_sha256'],
                         'target_refs': []},
            'deps': deps, 'contract_versions': versions}


def _fidelity(row, inst, versions):
    scope = _scope_names(row['path'])
    payload = closure_fidelity_v2.report(_lua_src(row['path']),
                                         closure_v2.doc(row['path']), scope)
    if payload is None:
        return None
    rep = {'kind': 'fidelity_report', 'artifact': 'closure',
           'identity': {'path': row['path'], 'function': None,
                        'script_sha256': row['source_sha256']},
           'payload': payload}
    return _record(inst['id'], 'O-FIDELITY', [rep], row, [], versions)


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
            builders.append(closure_actions.build(row, versions))
        elif ob == 'O-FIDELITY':
            builders.append(_fidelity(row, inst, versions))
    return [b for b in builders if b]


def _bind_rules(rules, omega):
    closure_deps.bind(rules)
    closure_handlers.bind(omega)
    closure_actions.bind(rules)
    closure_identity.STD_NAMES = {
        e['sig'].split('(')[0]
        for e in rules.primitives.get('lua_std_primitives', [])}
    closure_identity.LIB_DOMAINS = {
        e['domain'] for e in rules.primitives.get('lib_domain_functions', [])
        if e.get('domain')}


def _write_jsonl(path, rows):
    path.write_text('\n'.join(json.dumps(r, ensure_ascii=False,
                                         sort_keys=True) for r in rows)
                    + ('\n' if rows else ''), encoding='utf-8', newline='\n')


def run(out_dir, expect_zip=None):
    try:
        gate = closure_runmeta.db_gate(expect_zip)
        if gate is not None:
            raise ValueError(gate)
        contract = closure_inputs.load_contract()
        rules = closure_rules.Rules(contract)
        omega, base, edges, _cls, base_rows = closure_inputs.load_roster()
        _bind_rules(rules, omega)
        inputs = closure_runmeta.inputs()
        if inputs is None:
            raise ValueError('build_zip_hash_mismatch')
        rows = closure_inputs.load_ledger_rows()
        closure_inputs.universe_check(omega, base, rows)
    except ValueError as exc:
        print(f'gate: {exc}')
        return 2
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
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
    invented = sorted(set(records) - omega)
    if invented:
        raise ValueError(f'invented_keys: {invented[:3]}')
    unclaimed = sorted(omega - set(records))
    _write_jsonl(out / 'closure_records.jsonl',
                 [records[k] for k in sorted(records)])
    cards = closure_fold.fold(records, omega, base, edges, base_rows, rules)
    _write_jsonl(out / 'closure_cards.jsonl', cards)
    payload = closure_runmeta.build(records, unclaimed, cards, omega, versions,
                                    inputs)
    ok = not unclaimed and payload['counts']['cards_closed'] == \
        payload['counts']['root_cards'] and not payload['counts']['base_fail']
    payload['exit_code'] = 0 if ok else 1
    closure_runmeta.write(out, payload)
    print(f'records={len(records)} unclaimed={len(unclaimed)} '
          f'closed={payload["counts"]["cards_closed"]}/'
          f'{payload["counts"]["root_cards"]} '
          f'domains_closed={payload["counts"]["domains_closed"]}')
    if unclaimed:
        print('unclaimed sample:', unclaimed[:5])
    return payload['exit_code']
