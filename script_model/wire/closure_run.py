# -*- coding: utf-8 -*-
"""closure_run — 装配：Ω 实例分派构造器 → records/cards/run 三件产物。

判据守恒：认领集 ⊆ Ω 且与未认领集互斥；折叠 root/domain；run 用稳定投影
口径（source_db 仅 provenance）。产物写出为递归键序 JSONL。
"""
import pathlib

from . import (closure_actions, closure_declarations, closure_deps,
               closure_domain, closure_domains,
               closure_fidelity, closure_fidelity_v2, closure_fold,
               closure_handler_bind, closure_handlers, closure_identity,
               closure_inputs, closure_lifecycle, closure_rules,
               closure_runmeta, closure_structure, closure_v2)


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
    records = [b for b in builders if b]
    claimed = {record['id'] for record in records}
    for inst in row['translation']:
        if inst['status'] not in ('gap', 'unproven') or inst['id'] in claimed:
            continue
        record = closure_domain.build(row, inst, versions)
        if record:
            records.append(record)
    return records


def _bind_rules(rules, omega, rows):
    closure_deps.bind(rules)
    closure_handler_bind.bind(omega, closure_inputs.DOMAIN_FNS, rows)
    closure_actions.bind(rules)
    closure_identity.bind_primitives(rules)


def _domain_fidelity_failures():
    """D 四函数保真复核（逐函数；失败⇒该域/支持根卡不得 closed）。"""
    src = closure_fidelity.read_zip_lua('script/utility.lua')
    doc = closure_v2.doc('script/utility.lua')
    return [fn for fn in closure_inputs.DOMAIN_FNS
            if closure_fidelity_v2.report(src, doc, [fn]) is None]


def run(out_dir, expect_zip=None):
    try:
        gate = closure_runmeta.db_gate(expect_zip)
        if gate is not None:
            raise ValueError(gate)
        contract = closure_inputs.load_contract()
        rules = closure_rules.Rules(contract)
        omega, base, edges, _cls, base_rows = closure_inputs.load_roster()
        inputs = closure_runmeta.inputs()
        if inputs is None:
            raise ValueError('build_zip_hash_mismatch')
        rows = closure_inputs.load_ledger_rows()
        closure_inputs.universe_check(omega, base, rows)
        _bind_rules(rules, omega, rows)
    except ValueError as exc:
        print(f'gate: {exc}')
        return 2
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    versions = {'criteria': rules.criteria['version'],
                'primitives': rules.primitives['version'],
                'fields': rules.fields['version'],
                'roster_sha256': _roster_sha()}
    groups = {}
    for (path, ptr), row in sorted(rows.items()):
        scope = (path if path != 'script/utility.lua'
                 else ptr.split('/')[2])
        groups.setdefault(scope, []).append(row)
    records, errors = {}, {}
    for scope, grows in sorted(groups.items()):
        staging = []
        try:
            for row in grows:
                staging.extend(_dispatch(row, rules, rows, versions))
            ids = [r['id'] for r in staging]
            if len(set(ids)) != len(ids):
                raise ValueError('duplicate_claim')
            bad = sorted(set(ids) - omega)
            if bad:
                raise ValueError(f'invented_keys: {bad[:2]}')
        except Exception as exc:  # 逐卡/逐域事务：坏行零提交并落账
            errors[scope] = f'{type(exc).__name__}: {exc}'
            staging = []
        for record in staging:
            records[record['id']] = record
    fidelity_fail = _domain_fidelity_failures()
    cards, fold_errors = closure_fold.fold(
        records, omega, base, edges, base_rows, rules, errors, fidelity_fail)
    if fold_errors:  # 折叠异常主体零提交：抹记录后复折，其余主体照常交付
        records = closure_domains.drop_scope(records, set(fold_errors))
        errors.update(fold_errors)
        cards, fold_errors = closure_fold.fold(
            records, omega, base, edges, base_rows, rules, errors,
            fidelity_fail)
    unclaimed = sorted(omega - set(records))
    closure_runmeta.write_jsonl(out / 'closure_records.jsonl',
                                [records[k] for k in sorted(records)])
    closure_runmeta.write_jsonl(out / 'closure_cards.jsonl', cards)
    payload = closure_runmeta.build(records, unclaimed, cards, omega, base,
                                    versions, inputs)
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
