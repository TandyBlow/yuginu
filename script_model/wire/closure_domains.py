# -*- coding: utf-8 -*-
"""closure_domains — 域闭包的依赖传播：域→域必要依赖、环、开放账。

域闭合不能只看自身记录数/自身异常/自身保真：本域 O-DEP 记录里指向别的
function_domain 的依赖，必须由被依赖域的闭合状态兑现；环一律记为未证明。
"""


def scope_of(record_id):
    """记录 id → 主体（域函数名或根卡 path）。"""
    path, ptr = record_id.split('#')[0], record_id.split('#')[1]
    return ptr.split('/')[2] if path == 'script/utility.lua' else path


def drop_scope(records, scopes):
    return {key: rec for key, rec in records.items()
            if scope_of(key) not in scopes}


def dom_keys(omega, prefix):
    out = {}
    for key in omega:
        if key.startswith(prefix + '#'):
            fn = key.split('#')[1].split('/')[2]
            out.setdefault(fn, set()).add(key)
    return out


def dependencies(records, keys_map):
    """域→域依赖，来自本域记录的 function_domain dep。"""
    deps = {fn: set() for fn in keys_map}
    for fn, keys in keys_map.items():
        for key in keys:
            for dep in (records.get(key) or {}).get('deps') or []:
                if dep.get('kind') != 'function_domain':
                    continue
                target = (dep.get('domain_ref') or {}).get('domain_id')
                if target:
                    deps[fn].add(target)
    return deps


def cycle_members(deps):
    """返回落在依赖环上的域（不得当作已证明）。"""
    out = set()

    def reaches_self(start):
        seen, stack = set(), [start]
        while stack:
            for nxt in deps.get(stack.pop(), ()):
                if nxt == start:
                    return True
                if nxt not in seen:
                    seen.add(nxt)
                    stack.append(nxt)
        return False

    for fn in deps:
        if reaches_self(fn):
            out.add(fn)
    return out


def _key(fail):
    return (fail['stage'], fail['key'], fail['reason_code'])


def open_failures(deps, own):
    """own={fn:[failure]} 自身失败账 → 每域完整失败账（含依赖开/环）。"""
    cycles = cycle_members(deps)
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
