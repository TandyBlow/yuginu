# -*- coding: utf-8 -*-
"""verify_closure_contract_records — 记录级字段合同与依赖精确性。"""
import json

import verify_closure_payloads as payloads
from verify_closure_common import try_resolve
from verify_closure_context import contract, doc_at, ledger_rows
from verify_closure_expect import expected_identity
from verify_closure_expect_deps import expected_deps

from verify_closure_contract_evidence import check_evidence
from verify_closure_contract_nested import check_payload
from verify_closure_contract_schema import (DEP_KEYS, IDENT_KEYS, KIND_FOR,
                                             OBLIGATIONS, PAYLOAD_KEYS,
                                             RECORD_KEYS, REP_KEYS,
                                             _exact_keys)

def _dep_failure(dep):
    if not _exact_keys(dep, DEP_KEYS):
        return 'dep_shape'
    if dep.get('kind') not in ('instance', 'function_domain', 'primitive'):
        return 'dep_kind'
    if dep.get('kind') == 'instance':
        if not isinstance(dep.get('key'), str):
            return 'dep_key'
        if dep.get('domain_ref') is not None or \
                dep.get('primitive_id') is not None:
            return 'dep_slot'
    elif dep.get('kind') == 'function_domain':
        ref = dep.get('domain_ref')
        if not _exact_keys(ref, {'domain_id'}) or dep.get('key') is not None:
            return 'dep_domain'
    else:
        if not isinstance(dep.get('primitive_id'), str) or \
                dep.get('key') is not None:
            return 'dep_primitive'
    return None

def _record_ctx(record):
    path, ptr = record['id'].split('#')[0], record['id'].split('#')[1]
    doc = doc_at(path)
    c = contract()
    return {'record': record, 'path': path, 'ptr': ptr, 'doc': doc,
            'fn': ptr.split('/')[2] if ptr.startswith('/functions/')
            else None,
            'node': try_resolve(doc, ptr) if doc else None,
            'row': None, 'omega': c['omega'], 'codes': c['codes'],
            'rules': c['rules'], 'v8': c['atoms'], 'domains': c['domains']}

def canonical(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True)

def check_records(records):
    c = contract()
    failures = []
    seen = set()
    for record in records:
        rid = record.get('id')
        if not isinstance(rid, str):
            failures.append('record_id_type')
            continue
        if rid in seen:
            failures.append(f'duplicate_claim@{rid}')
        seen.add(rid)
        if not _exact_keys(record, RECORD_KEYS):
            failures.append(f'record_keys@{rid}')
            continue
        if rid not in c['omega']:
            failures.append(f'id_not_in_omega@{rid}')
            continue
        parts = rid.split('#')
        if len(parts) < 3 or parts[2] != record.get('obligation') or \
                record['obligation'] not in OBLIGATIONS:
            failures.append(f'obligation_mismatch@{rid}')
            continue
        if record.get('claim') != 'translated' or \
                record.get('basis_id') is not None:
            failures.append(f'claim_invalid@{rid}')
        if record.get('contract_versions') != c['versions']:
            failures.append(f'contract_versions@{rid}')
        reps = record.get('representations')
        if not isinstance(reps, list) or not reps:
            failures.append(f'empty_representations@{rid}')
            continue
        ctx = _record_ctx(record)
        ctx['row'] = ledger_rows().get((ctx['path'], ctx['ptr']))
        if ctx['node'] is None:
            failures.append(f'unresolvable_source@{rid}')
            continue
        if len(reps) != 1 or not _exact_keys(reps[0], REP_KEYS):
            failures.append(f'representation_shape@{rid}')
            continue
        rep = reps[0]
        kind = rep.get('kind')
        if kind not in PAYLOAD_KEYS or kind not in KIND_FOR.get(
                record['obligation'], set()):
            failures.append(f'representation_kind@{rid}')
            continue
        if rep.get('artifact') not in ('closure', 'v8_atoms'):
            failures.append(f'artifact@{rid}')
        if not _exact_keys(rep.get('payload'), PAYLOAD_KEYS[kind]):
            failures.append(f'payload_keys@{rid}')
            continue
        nested = check_payload(kind, rep['payload'])
        if nested:
            failures.append(f'{nested}@{rid}')
            continue
        if not _exact_keys(rep.get('identity'), IDENT_KEYS):
            failures.append(f'identity_shape@{rid}')
        elif rep['identity'] != expected_identity(record):
            failures.append(f'identity_object@{rid}')
        failures.extend(check_evidence(record, ctx))
        failures.extend(_dep_failures(record, rep.get('payload')))
        reason = payloads.check(kind, rep.get('payload') or {}, ctx)
        if reason:
            failures.append(f'{reason}@{rid}')
    failures.extend(_cycle_failures(records))
    if seen != c['omega']:
        missing = c['omega'] - seen
        failures.append(f'unclaimed_nonzero:{len(missing)}')
        invented = seen - c['omega']
        if invented:
            failures.append(f'invented_keys:{len(invented)}')
    return failures

def _cycle_failures(records):
    """instance 依赖必须无环（无证明循环不得自动销账）。"""
    graph = {}
    for record in records:
        rid = record.get('id')
        keys = []
        for dep in record.get('deps') or []:
            if dep.get('kind') == 'instance' and                     isinstance(dep.get('key'), str):
                keys.append(dep['key'])
        graph[rid] = keys
    state = {}

    def visit(node):
        if state.get(node) == 1:
            return True
        if state.get(node) == 2:
            return False
        state[node] = 1
        for nxt in graph.get(node, []):
            if nxt in graph and visit(nxt):
                return True
        state[node] = 2
        return False

    for node in graph:
        if state.get(node) is None and visit(node):
            return ['dep_cycle_unproved']
    return []

def _dep_failures(record, payload):
    rid = record['id']
    deps = record.get('deps')
    if not isinstance(deps, list):
        return [f'deps_type@{rid}']
    out = []
    for dep in deps:
        bad = _dep_failure(dep)
        if bad:
            out.append(f'{bad}@{rid}')
    expected = expected_deps(record, payload)
    if canonical(sorted(deps, key=canonical)) != canonical(
            sorted(expected, key=canonical)):
        out.append(f'deps_set@{rid}')
    for dep in deps:
        if dep.get('kind') == 'instance' and dep.get('key') not in \
                contract()['omega']:
            out.append(f'dep_out_of_omega@{rid}')
    return out
