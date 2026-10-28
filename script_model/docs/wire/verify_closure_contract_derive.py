# -*- coding: utf-8 -*-
"""verify_closure_contract_derive — 由冻结 roster/records 重算期望卡行。"""
import verify_closure_contract_domains as domains_mod
from verify_closure_context import (DOMAIN_PATH, REQUEST, contract, doc_at,
                                    sha_of)

EXEMPTION_CLASS = {'EX-TEXT-ONLY': 'text_only',
                   'EX-IDENT-PROVEN': 'helper_call'}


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


def is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def expected_base(card_path):
    c = contract()
    out = []
    for bid in sorted(b for b in c['base'] if b.startswith(card_path + '#')):
        row = c['base'][bid]
        kind = ('atom_ref' if row.get('existing_evidence') == 'atom_ref'
                else 'exemption')
        item = {'id': bid, 'kind': kind, 'basis_id': None,
                'ledger_basis': None, 'atom': None, 'verdict': 'fail'}
        if kind == 'exemption':
            item['basis_id'] = row.get('basis_id')
            item['ledger_basis'] = row.get('ledger_basis')
            decl = c['exemptions'].get(item['basis_id'] or '')
            if decl and EXEMPTION_CLASS.get(item['basis_id']) == \
                    row.get('class') and row.get('status') == \
                    'not_applicable':
                item['verdict'] = 'pass'
            out.append(item)
            continue
        atom = c['atoms'].get((row['path'], bid.split('#')[1]))
        if atom and atom['script_sha256'] == sha_of(row['path']):
            item['atom'] = {'path': atom['path'],
                            'function': atom['function'],
                            'script_sha256': atom['script_sha256']}
            item['verdict'] = 'pass'
        out.append(item)
    return out


def expected_domains():
    c = contract()
    adj = _adjacency(c['edges'])
    reach = {p: _reach(p, adj) for p in REQUEST}
    return reach, domains_mod.dom_keys(c['omega'], DOMAIN_PATH)


_FIDELITY = {}


def _domain_fidelity_failures():
    """核验器自带扫描：D 四函数逐函数保真（结论缓存）。"""
    if 'fns' not in _FIDELITY:
        from verify_closure_scan import lua_inventory, read_zip_lua
        from verify_closure_scan_v2 import inventory as v2_inventory
        src = read_zip_lua(DOMAIN_PATH)
        fails = []
        for fn in sorted({k.split('#')[1].split('/')[2]
                          for k in contract()['omega']
                          if k.startswith(DOMAIN_PATH + '#')}):
            lua = lua_inventory(src, [fn], False).get(fn)
            v2 = v2_inventory(doc_at(DOMAIN_PATH), [fn]).get(fn)
            if lua is None or lua != v2:
                fails.append(fn)
        _FIDELITY['fns'] = fails
    return set(_FIDELITY['fns'])


def derive(records):
    """由 records + 冻结合同重算 root/domain 期望行（不含 run）。"""
    c = contract()
    reach, dom_keys = expected_domains()
    claimed = {r['id'] for r in records}
    fidelity_fail = _domain_fidelity_failures()
    facts, own, audit = {}, {}, {}
    for fn, keys in sorted(dom_keys.items()):
        got = sum(1 for k in keys if k in claimed)
        missing = sorted(keys - claimed)
        failures = [{'stage': 'records', 'key': k,
                     'reason_code': 'missing_record'} for k in missing]
        if fn in fidelity_fail:
            failures.append({'stage': 'fidelity', 'key': fn,
                             'reason_code': 'fidelity_mismatch'})
        audit[fn] = got == 0 and bool(missing)
        facts[fn] = got
        own[fn] = [{'stage': 'records', 'key': fn,
                    'reason_code': 'missing_record'}] if audit[fn]             else failures
    deps = domains_mod.dependencies(records, dom_keys)
    fails, _open, _cycles = domains_mod.open_failures(deps, own)
    domains = {}
    for fn, keys in sorted(dom_keys.items()):
        got = facts[fn]
        status = 'audit_failed' if audit[fn] else (
            'closed' if not fails[fn] else 'gap_listed')
        domains[fn] = {'scope': 'domain', 'domain_id': fn,
                       'identity': {'path': DOMAIN_PATH, 'function': fn,
                                    'script_sha256': sha_of(DOMAIN_PATH)},
                       'supports_roots': sorted(
                           p for p in REQUEST if fn in reach[p]),
                       'instances_total': len(keys), 'claimed': got,
                       'unclaimed': len(keys) - got,
                       'translation_status': status, 'failures': fails[fn]}
    roots = {}
    for path in REQUEST:
        keys = {k for k in c['omega'] if k.startswith(path + '#')}
        got = sum(1 for k in keys if k in claimed)
        base = expected_base(path)
        supported = sorted(d for d in reach[path] if d in domains)
        if got == 0 and keys - claimed:
            failures = [{'stage': 'records', 'key': path,
                         'reason_code': 'missing_record'}]
            status = 'audit_failed'
            base = []
        else:
            failures = [{'stage': 'records', 'key': k,
                         'reason_code': 'missing_record'}
                        for k in sorted(keys - claimed)]
            failures += [{'stage': 'verify', 'key': v['id'],
                          'reason_code': 'roster_mismatch'}
                         for v in base if v['verdict'] != 'pass']
            failures += [{'stage': 'fold', 'key': d,
                          'reason_code': 'domain_open'}
                         for d in supported
                         if domains[d]['translation_status'] != 'closed']
            status = 'closed' if not failures else 'gap_listed'
        roots[path] = {'scope': 'root', 'path': path,
                       'instances_total': len(keys), 'claimed': got,
                       'unclaimed': len(keys) - got, 'base_verified': base,
                       'supported_domains': supported,
                       'translation_status': status, 'failures': failures}
    return roots, domains


