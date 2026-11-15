# -*- coding: utf-8 -*-
"""verify_closure_contract_run — run.json 版本/请求/输入/计数/退出码复算。"""
import hashlib

from verify_closure_context import (DB, DOMAIN_PATH, REQUEST, V8, ZIP,
                                   contract, resolve_ledger)

RUN_KEYS = {'schema', 'request', 'contract_versions', 'counts', 'inputs',
            'exit_code'}
COUNT_KEYS = {'root_cards', 'root_total', 'root_open', 'root_base',
              'domain_keys', 'claimed', 'unclaimed', 'base_pass', 'base_fail',
              'cards_closed', 'cards_gap_listed', 'cards_audit_failed',
              'domains_closed', 'domains_open'}
INPUT_KEYS = {'node_ledger_sha256', 'per_card_sha256', 'backlog_sha256',
              'coverage_sha256', 'source_manifest_sha256', 'v8_atoms_sha256',
              'lua_zip_sha256', 'source_db'}
COMPLETENESS = DB.parent / 'completeness_fix_f40264b'
FILES = {'per_card_sha256': COMPLETENESS / 'per_card.jsonl',
         'backlog_sha256': COMPLETENESS / 'backlog.json',
         'coverage_sha256': COMPLETENESS / 'coverage_matrix.json',
         'source_manifest_sha256': COMPLETENESS / 'source_manifest.json',
         'v8_atoms_sha256': V8,
         'lua_zip_sha256': ZIP}
_SHA = {}


def _sha(path):
    key = str(path)
    if key not in _SHA:
        digest = hashlib.sha256()
        with open(path, 'rb') as stream:
            for chunk in iter(lambda: stream.read(1 << 20), b''):
                digest.update(chunk)
        _SHA[key] = digest.hexdigest()
    return _SHA[key]


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def expected_counts(records, cards):
    """分母按冻结 roster 重算（请求义务全集 + R_base 条数），分子按交付统计。"""
    c = contract()
    roots = [x for x in cards if x.get('scope') == 'root']
    domains = [x for x in cards if x.get('scope') == 'domain']
    base = [v for x in roots for v in x.get('base_verified') or []]
    root_keys = [k for k in c['omega'] if not k.startswith(DOMAIN_PATH + '#')]
    claimed = {r['id'] for r in records}
    return {'root_cards': len(roots),
            'root_total': len(root_keys) + len(c['base']),
            'root_open': len(root_keys),
            'root_base': len(c['base']),
            'domain_keys': len(c['omega']) - len(root_keys),
            'claimed': len(claimed),
            'unclaimed': len(c['omega'] - claimed),
            'base_pass': sum(1 for v in base if v.get('verdict') == 'pass'),
            'base_fail': sum(1 for v in base if v.get('verdict') != 'pass'),
            'cards_closed': sum(1 for x in roots
                                if x.get('translation_status') == 'closed'),
            'cards_gap_listed': sum(
                1 for x in roots
                if x.get('translation_status') == 'gap_listed'),
            'cards_audit_failed': sum(
                1 for x in roots
                if x.get('translation_status') == 'audit_failed'),
            'domains_closed': sum(
                1 for x in domains
                if x.get('translation_status') == 'closed'),
            'domains_open': sum(
                1 for x in domains
                if x.get('translation_status') != 'closed')}


def expected_inputs():
    values = {key: _sha(path) for key, path in FILES.items()}
    values['node_ledger_sha256'] = _sha(resolve_ledger())
    values['source_db'] = {'declared_path': str(DB), 'sha256': _sha(DB),
                           'role': 'provenance-only'}
    return values


def expected_exit(counts):
    ok = (counts['unclaimed'] == 0 and counts['base_fail'] == 0
          and counts['cards_closed'] == counts['root_cards']
          and counts['cards_audit_failed'] == 0)
    return 0 if ok else 1


def check_run(run, records, cards):
    out = []
    if not isinstance(run, dict) or set(run) != RUN_KEYS:
        return ['run_keys']
    if run.get('schema') != 'closure-run-v1':
        out.append('run_schema')
    if run.get('request') != list(REQUEST):
        out.append('run_request')
    if run.get('contract_versions') != contract()['versions']:
        out.append('run_versions')
    counts = run.get('counts')
    if not isinstance(counts, dict) or set(counts) != COUNT_KEYS:
        out.append('run_counts_keys')
    else:
        want = expected_counts(records, cards)
        for key in COUNT_KEYS:
            if not _is_int(counts.get(key)) or counts.get(key) != want[key]:
                out.append(f'run_count:{key}')
        if run.get('exit_code') != expected_exit(want):
            out.append('run_exit')
    if not _is_int(run.get('exit_code')):
        out.append('run_exit_type')
    inputs = run.get('inputs')
    if not isinstance(inputs, dict) or set(inputs) != INPUT_KEYS:
        out.append('run_inputs_keys')
    else:
        want = expected_inputs()
        for key in INPUT_KEYS:
            if key == 'source_db':
                db = inputs.get('source_db') or {}
                if set(db) != {'declared_path', 'sha256', 'role'} or \
                        db != want['source_db']:
                    out.append('run_input:source_db')
                continue
            if inputs.get(key) != want[key]:
                out.append(f'run_input:{key}')
    return out
