# -*- coding: utf-8 -*-
"""role_stage — 比较阶段：位点所在函数的装配角色 vs 生产 V2 的 handler 表。

独立侧从源码建立「函数 → (效果变量, 角色)」；生产 V2 在每个效果记录里带
`handlers`（角色 → `fn/<函数名>`）。这里逐位点比较两侧的角色集合，输出
`role_agrees` / `role_differs` / `role_missing_in_production` / `unwired`。

中性边界：只比「哪个函数被装配成哪个角色」，不比 handler 体内语义。
"""
from second_impl import lua_parse_stmt, slice_role


def _split_node_id(node_id):
    """生产效果 node_id → (变量名, scope)；`e2@activate` → ('e2','activate')。"""
    raw = str(node_id or '')
    var, _, scope = raw.partition('@')
    return var, (scope or None)


def production_wirings(doc):
    """生产 V2：{函数短名: [(效果变量, 角色, scope)]}。"""
    out = {}
    for effect in doc.get('effects') or []:
        var, scope = _split_node_id(effect.get('node_id'))
        for role, target in (effect.get('handlers') or {}).items():
            name = str(target)
            if name.startswith('fn/'):
                name = name[len('fn/'):]
            out.setdefault(name.split('.')[-1], []).append(
                {'effect_var': var, 'role': role, 'scope': scope})
    return out


def _norm_scope(scope):
    """scope 归一：生产在 initial_effect 里装配时省略 `@scope`，独立侧会写出
    该函数名；两者指同一处，统一成 `<initial>` 再比。"""
    if scope in (None, '', 'initial_effect'):
        return '<initial>'
    return scope


def classify(path, facts, doc):
    prod = production_wirings(doc)
    rows = []
    for fact in facts:
        function = fact.get('function')
        short = function.split('.')[-1] if function else None
        mine = sorted((r['effect_var'], r['role'],
                       _norm_scope(r['scope'])) for r in fact['roles'])
        theirs = sorted((r['effect_var'], r['role'],
                         _norm_scope(r['scope']))
                        for r in prod.get(short, [])) if short else []
        if not mine and not theirs:
            status = 'unwired'
        elif mine == theirs:
            status = 'role_agrees'
        elif not theirs:
            status = 'role_missing_in_production'
        elif not mine:
            status = 'role_missing_in_independent'
        else:
            status = 'role_differs'
        rows.append({'path': path, 'line': fact['line'],
                     'function': function, 'method': fact.get('method'),
                     'independent_roles': mine,
                     'production_roles': theirs,
                     'status': status})
    return rows


def summarize(rows):
    counts = {}
    for row in rows:
        counts[row['status']] = counts.get(row['status'], 0) + 1
    methods = {}
    for row in rows:
        methods[row['method']] = methods.get(row['method'], 0) + 1
    return {'sites': len(rows), 'statuses': dict(sorted(counts.items())),
            'methods': dict(sorted(methods.items()))}


def negative_wiring_removed(src_loader, path='script/c11508758.lua'):
    """把装配目标改成 nil → 独立侧该函数应变成无角色。"""
    src = src_loader(path)
    before = slice_role.wirings(src)
    mutated = src.replace('e1:SetOperation(c11508758.ctlop)',
                          'e1:SetOperation(nil)', 1)
    after = slice_role.wirings(mutated)
    detected = 'ctlop' in before and 'ctlop' not in after
    return {'expected': 'wiring_disappears',
            'detected': detected,
            'before': {'ctlop_roles': [r['role'] for r in
                                       before.get('ctlop', [])]},
            'after': {'ctlop_roles': [r['role'] for r in
                                      after.get('ctlop', [])]},
            'mutation': 'replace the SetOperation target with nil'}


def negative_wiring_retargeted(src_loader, path='script/c11508758.lua'):
    """把装配目标换成另一个已有函数 → 角色归属必须改变。"""
    src = src_loader(path)
    before = slice_role.wirings(src)
    mutated = src.replace('e1:SetOperation(c11508758.ctlop)',
                          'e1:SetOperation(c11508758.ctlcon)', 1)
    after = slice_role.wirings(mutated)
    detected = ('ctlop' in before and 'ctlop' not in after and
                'ctlcon' in after and
                'operation' in {r['role'] for r in after['ctlcon']})
    return {'expected': 'role_moves_to_other_function',
            'detected': detected,
            'before': {'ctlop': [r['role'] for r in before.get('ctlop', [])],
                       'ctlcon': [r['role'] for r in before.get('ctlcon', [])]},
            'after': {'ctlop': [r['role'] for r in after.get('ctlop', [])],
                      'ctlcon': [r['role'] for r in after.get('ctlcon', [])]},
            'mutation': 'retarget SetOperation to c11508758.ctlcon'}


def negative_no_invented_roles(src_loader, path='script/constant.lua'):
    """控制用例：库文件里没有 `eN:SetXxx(f)` 装配时，映射必须为空（不虚构角色）。"""
    src = src_loader(path)
    mapping = slice_role.wirings(src)
    return {'expected': 'no_invented_roles',
            'detected': mapping == {},
            'before': {'mapping_size': len(mapping)},
            'after': {'mapping_size': len(mapping)},
            'mutation': 'none (control: library file has no effect wiring)'}
