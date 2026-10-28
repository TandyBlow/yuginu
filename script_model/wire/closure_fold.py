# -*- coding: utf-8 -*-
"""closure_fold — 逐卡/逐域折叠：base 核验、域闭包（含依赖传播）、行形。

折叠按主体（根卡/域）事务化：某主体折叠异常时该主体落 audit_failed + 失败
账，其余主体照常交付；run 收到 fold_errors 后抹掉该主体已写记录再复折。
"""
from . import closure_base, closure_domains, closure_inputs

DOMAIN_PATH = 'script/utility.lua'
_base_row = closure_base.base_row  # 折叠期唯一入口（可被故障注入替换）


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


def _domain_own(fn, keys, records, errors, fidelity_fail):
    """域自身失败账 → (claimed, failures, audit)。"""
    got = sum(1 for k in keys if k in records)
    missing = sorted(keys - set(records))
    if fn in errors or (got == 0 and missing):
        return got, [{'stage': 'records', 'key': fn,
                      'reason_code': 'missing_record'}], True
    own = [{'stage': 'records', 'key': key, 'reason_code': 'missing_record'}
           for key in missing]
    if fn in fidelity_fail:
        own.append({'stage': 'fidelity', 'key': fn,
                    'reason_code': 'fidelity_mismatch'})
    return got, own, False


def _domain_rows(records, omega, errors, fidelity_fail, reach):
    keys_map = closure_domains.dom_keys(omega, DOMAIN_PATH)
    fold_errors, facts = {}, {}
    for fn, keys in sorted(keys_map.items()):
        try:
            facts[fn] = _domain_own(fn, keys, records, errors, fidelity_fail)
        except Exception as exc:  # 逐域事务：该域零提交并落账
            fold_errors[fn] = f'{type(exc).__name__}: {exc}'
            facts[fn] = (0, [{'stage': 'fold', 'key': fn,
                              'reason_code': 'fold_failed'}], True)
    own = {fn: fact[1] for fn, fact in facts.items()}
    deps = closure_domains.dependencies(records, keys_map)
    fails, _open, _cycles = closure_domains.open_failures(deps, own)
    sha = closure_base.zip_sha(DOMAIN_PATH)
    rows = []
    for fn, keys in sorted(keys_map.items()):
        got, _own, audit = facts[fn]
        failures = fails[fn]
        status = 'audit_failed' if audit else (
            'closed' if not failures else 'gap_listed')
        rows.append({'scope': 'domain', 'domain_id': fn,
                     'identity': {'path': DOMAIN_PATH, 'function': fn,
                                  'script_sha256': sha},
                     'supports_roots': sorted(p for p in
                                              closure_inputs.REQUEST
                                              if fn in reach[p]),
                     'instances_total': len(keys), 'claimed': got,
                     'unclaimed': len(keys) - got,
                     'translation_status': status, 'failures': failures})
    return rows, fold_errors, {d['domain_id']: d['translation_status']
                               for d in rows}


def _root_header(path, omega, records):
    keys = {k for k in omega if k.startswith(path + '#')}
    claimed = sum(1 for k in keys if k in records)
    return keys, claimed


def _root_row(path, omega, records, base, base_rows, rules, reach, dom_status,
              errors, atoms):
    keys, claimed = _root_header(path, omega, records)
    supported = sorted(d for d in reach[path] if d in dom_status)
    row = {'scope': 'root', 'path': path, 'instances_total': len(keys),
           'claimed': claimed, 'unclaimed': len(keys) - claimed,
           'supported_domains': supported}
    if path in errors:
        row['base_verified'] = [_base_row(
                    {'id': b, 'row': base_rows[b]}, rules, atoms)
                                for b in sorted(
                                    b for b in base if b.startswith(
                                        path + '#'))]
        row['failures'] = [{'stage': 'records', 'key': path,
                            'reason_code': 'missing_record'}]
        row['translation_status'] = 'audit_failed'
        return row
    verified = [_base_row({'id': b, 'row': base_rows[b]}, rules,
                                               atoms)
                for b in sorted(b for b in base if b.startswith(path + '#'))]
    failures = [{'stage': 'records', 'key': key,
                 'reason_code': 'missing_record'}
                for key in sorted(keys - set(records))]
    failures += [{'stage': 'verify', 'key': v['id'],
                  'reason_code': 'roster_mismatch'}
                 for v in verified if v['verdict'] != 'pass']
    failures += [{'stage': 'fold', 'key': d, 'reason_code': 'domain_open'}
                 for d in supported if dom_status[d] != 'closed']
    row['base_verified'] = verified
    row['failures'] = failures
    row['translation_status'] = 'closed' if not failures else 'gap_listed'
    return row


def _root_audit_row(path, omega, records, base, base_rows, reach, dom_status):
    keys, claimed = _root_header(path, omega, records)
    return {'scope': 'root', 'path': path, 'instances_total': len(keys),
            'claimed': claimed, 'unclaimed': len(keys) - claimed,
            'base_verified': [closure_base.base_placeholder(
                {'id': b, 'row': base_rows[b]})
                              for b in sorted(
                                  b for b in base if b.startswith(
                                      path + '#'))],
            'supported_domains': sorted(d for d in reach[path]
                                        if d in dom_status),
            'translation_status': 'audit_failed',
            'failures': [{'stage': 'fold', 'key': path,
                          'reason_code': 'fold_failed'}]}


def fold(records, omega, base, edges, base_rows, rules, errors=None,
         fidelity_fail=None):
    errors = dict(errors or {})
    fidelity_fail = set(fidelity_fail or ())
    adj = _adjacency(edges)
    reach = {path: _reach(path, adj) for path in closure_inputs.REQUEST}
    domain_rows, fold_errors, dom_status = _domain_rows(
        records, omega, errors, fidelity_fail, reach)
    atoms = closure_base.atom_index()
    cards = []
    for path in closure_inputs.REQUEST:
        try:
            cards.append(_root_row(path, omega, records, base, base_rows,
                                   rules, reach, dom_status, errors, atoms))
        except Exception as exc:  # 逐卡事务：该卡零提交并落账
            fold_errors[path] = f'{type(exc).__name__}: {exc}'
            cards.append(_root_audit_row(path, omega, records, base,
                                         base_rows, reach, dom_status))
    return cards + domain_rows, fold_errors
