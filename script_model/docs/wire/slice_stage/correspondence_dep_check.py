# -*- coding: utf-8 -*-
"""correspondence_dep_check — O-DEP 记录读取与逐调用判据（全池内容核验用）。"""
import json
import pathlib

from . import correspondence_content


def dep_records(delivery_dir, path):
    """只解析 O-DEP 行，避免为无关记录付 JSON 代价。"""
    target = pathlib.Path(delivery_dir) / 'records' / (
        path.split('/')[-1] + '.jsonl')
    if not target.exists():
        return []
    out = []
    with target.open('rb') as stream:
        for raw in stream:
            if b'"obligation": "O-DEP"' in raw or \
                    b'"obligation":"O-DEP"' in raw:
                out.append(json.loads(raw.decode('utf-8')))
    return out


def deps(records, ptr):
    return [rec for rec in records if rec.get('obligation') == 'O-DEP'
            and (rec.get('evidence') or {}).get('source_ptr') == ptr]


def endpoint_id(call, maps):
    """调用 → 合同条目；冒号/点号/裸调用分别查表。"""
    if call['shape'] == 'invoke':
        return maps['colon'].get(call['method'])
    if call['shape'] == 'field_call' and call.get('receiver_kind') == 'name':
        return maps['dot'].get(f"{call['receiver']}.{call['method']}")
    if call['shape'] == 'name_call':
        return maps['bare'].get(call['method'])
    return None


def target_matches(entry, payload):
    target = payload.get('target') or {}
    if entry['kind'] == 'lib_function':
        return (target.get('ref_kind') == 'function_domain'
                and target.get('domain_id') == entry['domain_id'])
    return (target.get('ref_kind') == 'primitive'
            and target.get('primitive_id') == entry['id'])


def check_call(call, entry, owed, records, totals, sha):
    """单次调用的 E1–E4 判定；只累加计数，不抛异常。"""
    found = deps(records, call['ptr'])
    if not owed:
        if found:
            totals['C8_dep_not_owed'] += 1
        else:
            totals['unjudged_ledger_obligation_absent'] += 1
        return
    if not found:
        totals['C8_dep_absent'] += 1
        return
    if len(found) > 1:
        totals['C8_dep_multiple'] += 1
        return
    reps = found[0].get('representations') or []
    if len(reps) != 1 or reps[0].get('kind') != 'dep_record':
        totals['C8_representation'] += 1
        return
    if (found[0].get('evidence') or {}).get('source_sha256') != sha:
        totals['C8_dep_sha_mismatch'] += 1
        return
    payload = reps[0].get('payload') or {}
    if not target_matches(entry, payload):
        totals['C8_endpoint_mismatch'] += 1
        return
    exits = []
    status, unjudged = correspondence_content._arg_check(call, payload, exits)
    totals['checked'] += 1
    totals['unjudged_args'] += unjudged
    for exit in exits:
        totals[exit] += 1
    totals['content_failed' if status == 'failed' else 'content_proven'] += 1
    for arg in call.get('args') or []:
        totals['arg_' + str(arg['value_kind'])] += 1
