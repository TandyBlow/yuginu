# -*- coding: utf-8 -*-
"""verify_closure_contract_domains — 域闭包依赖传播的重算（核验器副本）。

与生产侧规则独立实现：域→域依赖取自该域 O-DEP 记录的 function_domain dep；
被依赖域未闭合或落环→本域开放（domain_open / cycle_unproved）。
"""


def dom_keys(omega, prefix):
    out = {}
    for key in omega:
        if key.startswith(prefix + '#'):
            fn = key.split('#')[1].split('/')[2]
            out.setdefault(fn, set()).add(key)
    return out


def dependencies(records, keys_map):
    deps = {fn: set() for fn in keys_map}
    for fn, keys in keys_map.items():
        for key in keys:
            record = next((r for r in records if r.get('id') == key), None)
            for dep in (record or {}).get('deps') or []:
                if dep.get('kind') != 'function_domain':
                    continue
                target = (dep.get('domain_ref') or {}).get('domain_id')
                if target:
                    deps[fn].add(target)
    return deps


def _reaches_self(start, deps):
    seen, stack = set(), [start]
    while stack:
        for nxt in deps.get(stack.pop(), ()):
            if nxt == start:
                return True
            if nxt not in seen:
                seen.add(nxt)
                stack.append(nxt)
    return False


def open_failures(deps, own):
    """own={fn:[failure]} → ({fn: 完整失败账}, 开放集, 环集)。"""
    cycles = {fn for fn in deps if _reaches_self(fn, deps)}
    open_set = {fn for fn, fails in own.items() if fails}
    open_set |= cycles
    changed = True
    while changed:
        changed = False
        for fn in deps:
            if fn in open_set or not (deps[fn] & open_set):
                continue
            open_set.add(fn)
            changed = True
    out = {}
    for fn in deps:
        fails = list(own.get(fn) or [])
        if fn in cycles:
            fails.append({'stage': 'fold', 'key': fn,
                          'reason_code': 'cycle_unproved'})
        elif not fails:
            fails += [{'stage': 'fold', 'key': dep,
                       'reason_code': 'domain_open'}
                      for dep in sorted(deps[fn]) if dep in open_set]
        out[fn] = fails
    return out, open_set, cycles
