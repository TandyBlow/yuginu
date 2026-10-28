# -*- coding: utf-8 -*-
"""closure_fold — 逐卡/逐域折叠：base 核验、域闭包、root/domain 行形。"""
import hashlib
import json

from . import closure_fidelity, closure_inputs

DOMAIN_PATH = 'script/utility.lua'
EXEMPTION_CLASS = {'EX-TEXT-ONLY': 'text_only',
                   'EX-IDENT-PROVEN': 'helper_call'}
_atoms = None
_sha_cache = {}


def atom_index():
    """(path, site) → v8 atom（身份字段供 base_verified 引用）。"""
    global _atoms
    if _atoms is None:
        from .closure_actions import ATOMS
        _atoms = {}
        with open(ATOMS, encoding='utf-8') as stream:
            for line in stream:
                atom = json.loads(line)
                _atoms.setdefault((atom['path'], atom['site']), atom)
    return _atoms


def zip_sha(path):
    """冻结 zip 内脚本正文 SHA（与总账 source_sha256 同口径）。"""
    if path not in _sha_cache:
        src = closure_fidelity.read_zip_lua(path)
        _sha_cache[path] = hashlib.sha256(src.encode('utf-8')).hexdigest()
    return _sha_cache[path]


def _adjacency(edges):
    adj = {}
    for edge in edges.values():
        adj.setdefault(edge['from'], set()).add(edge['to'])
    return adj


def _reach(start, adj):
    seen, stack = set(), [start]
    while stack:
        for nxt in adj.get(stack.pop(), ()):
            if nxt not in seen:
                seen.add(nxt)
                stack.append(nxt)
    return seen


def _base_row(item, rules, atoms):
    row = item['row']
    kind = 'atom_ref' if row.get('existing_evidence') == 'atom_ref' \
        else 'exemption'
    out = {'id': item['id'], 'kind': kind, 'basis_id': None,
           'ledger_basis': None, 'atom': None, 'verdict': 'fail'}
    if kind == 'exemption':
        out['basis_id'] = row.get('basis_id')
        out['ledger_basis'] = row.get('ledger_basis')
        declared = rules.exemptions.get(out['basis_id'] or '')
        shaped = EXEMPTION_CLASS.get(out['basis_id']) == row.get('class')
        if declared and shaped and row.get('status') == 'not_applicable':
            out['verdict'] = 'pass'
        return out
    atom = atoms.get((row['path'], item['id'].split('#')[1]))
    if atom and atom['script_sha256'] == zip_sha(row['path']):
        out['atom'] = {'path': atom['path'], 'function': atom['function'],
                       'script_sha256': atom['script_sha256']}
        out['verdict'] = 'pass'
    return out


def fold(records, omega, base, edges, base_rows, rules, errors=None,
         fidelity_fail=None):
    errors = errors or {}
    fidelity_fail = set(fidelity_fail or ())
    adj = _adjacency(edges)
    dom_keys = {}
    for key in omega:
        if key.startswith(DOMAIN_PATH + '#'):
            fn = key.split('#')[1].split('/')[2]
            dom_keys.setdefault(fn, set()).add(key)
    reach = {path: _reach(path, adj) for path in closure_inputs.REQUEST}
    sha = zip_sha(DOMAIN_PATH)
    domain_rows = []
    for fn, keys in sorted(dom_keys.items()):
        claimed = sum(1 for k in keys if k in records)
        supports = sorted(p for p in closure_inputs.REQUEST if fn in reach[p])
        failures = []
        if fn in errors:
            status = 'audit_failed'
            failures.append({'stage': 'records', 'key': fn,
                             'reason_code': 'missing_record'})
        else:
            failures += [{'stage': 'records', 'key': key,
                          'reason_code': 'missing_record'}
                         for key in sorted(keys - set(records))]
            if fn in fidelity_fail:
                failures.append({'stage': 'fidelity', 'key': fn,
                                 'reason_code': 'fidelity_mismatch'})
            status = 'closed' if not failures else 'gap_listed'
        domain_rows.append({'scope': 'domain', 'domain_id': fn,
                            'identity': {'path': DOMAIN_PATH, 'function': fn,
                                         'script_sha256': sha},
                            'supports_roots': supports,
                            'instances_total': len(keys),
                            'claimed': claimed,
                            'unclaimed': len(keys) - claimed,
                            'translation_status': status,
                            'failures': failures})
    dom_status = {d['domain_id']: d['translation_status']
                  for d in domain_rows}
    cards = []
    for path in closure_inputs.REQUEST:
        keys = {k for k in omega if k.startswith(path + '#')}
        bkeys = {b for b in base if b.startswith(path + '#')}
        verified = [_base_row({'id': b, 'row': base_rows[b]}, rules,
                              atom_index()) for b in sorted(bkeys)]
        claimed = sum(1 for k in keys if k in records)
        supported = sorted(d for d in reach[path] if d in dom_status)
        if path in errors:
            failures = [{'stage': 'records', 'key': path,
                         'reason_code': 'missing_record'}]
            cards.append({'scope': 'root', 'path': path,
                          'instances_total': len(keys), 'claimed': claimed,
                          'unclaimed': len(keys) - claimed,
                          'base_verified': verified,
                          'supported_domains': supported,
                          'translation_status': 'audit_failed',
                          'failures': failures})
            continue
        failures = [{'stage': 'records', 'key': key,
                     'reason_code': 'missing_record'}
                    for key in sorted(keys - set(records))]
        failures += [{'stage': 'verify', 'key': v['id'],
                      'reason_code': 'roster_mismatch'}
                     for v in verified if v['verdict'] != 'pass']
        failures += [{'stage': 'fold', 'key': d, 'reason_code': 'domain_open'}
                     for d in supported if dom_status[d] != 'closed']
        closed = not failures
        cards.append({'scope': 'root', 'path': path,
                      'instances_total': len(keys), 'claimed': claimed,
                      'unclaimed': len(keys) - claimed,
                      'base_verified': verified,
                      'supported_domains': supported,
                      'translation_status': 'closed' if closed
                      else 'gap_listed', 'failures': failures})
    return cards + domain_rows
