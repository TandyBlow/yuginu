# -*- coding: utf-8 -*-
"""effects_stage — 比较阶段：独立效果事实 vs 生产 V2 效果记录。

逐效果对象比较四件事（都来自源码可查的事实）：
1. **身份**：独立侧 `(效果变量, 作用域)` vs 生产 `node_id`（`e1` / `e2@activate`）；
2. **类型组合**：`SetType` 实参原文（顺序照源）vs 生产 `attrs[SetType]` 归一形；
3. **码**：`SetCode` 实参原文 vs 生产 `attrs[SetCode]`；
4. **装配序列**：`eN:SetXxx(...)` 的方法名序列与条数。

顺序差异单列（`type_order_only`），因为「同一组常量不同书写顺序」不是语义差异；
缺失/多出则记为差异。中性输出，不含闭合声明。
"""
from second_impl import slice_norm

TARGET_SETS = ('SetType', 'SetCode', 'SetProperty', 'SetCategory', 'SetRange',
               'SetTargetRange', 'SetCountLimit', 'SetReset', 'SetDescription')


def _prod_effects(doc):
    """生产效果记录 → {node_id: {attrs: [(set, arg_sig)], ...}}。"""
    out = {}
    for effect in doc.get('effects') or []:
        node_id = str(effect.get('node_id') or '')
        attrs = []
        for attr in effect.get('attrs') or []:
            args = attr.get('args') or []
            attrs.append((attr.get('set'),
                          slice_norm.prod_sig(args[0]) if args else ('none',)))
        out[node_id] = {'attrs': attrs, 'origin': effect.get('origin')}
    return out


def _norm_scope(scope):
    if scope in (None, '', 'initial_effect'):
        return '<initial>'
    return scope


def _mine_key(fact):
    """独立侧身份 → (变量含序号, 归一作用域)：`e2#2@activate` → ('e2#2','activate')。"""
    var = fact['effect_var']
    if fact.get('ordinal', 1) > 1:
        var = f"{var}#{fact['ordinal']}"
    return (var, _norm_scope(fact['scope']))


def _prod_key(node_id):
    var, _, scope = str(node_id).partition('@')
    return (var, _norm_scope(scope or None))


def _mine_type(fact):
    """SetType 实参原文 → 归一形（常量组合按源顺序保留）。"""
    text = fact.get('type_text')
    if not text:
        return None
    return tuple(part.strip() for part in text.split('+') if part.strip())


def _mine_code(fact):
    text = fact.get('code_text')
    return None if text is None else text.strip()


def _prod_attr(prod, method):
    for name, sig in prod['attrs']:
        if name == method:
            return sig
    return None


def _prod_const_combo(sig):
    """生产 SetType 归一形 → 常量名元组（单个 ConstRef 或 BinOp + 链）。"""
    if not sig:
        return None
    if sig[0] == 'name':
        return (sig[1],)
    out = []

    def walk(node):
        if not isinstance(node, tuple):
            return
        if node[0] == 'binop' and node[1] == '+':
            walk(node[2])
            walk(node[3])
        elif node[0] == 'name':
            out.append(node[1])

    walk(sig)
    return tuple(out) if out else None


def _prod_const_name(sig):
    if sig and sig[0] == 'name':
        return sig[1]
    if sig and sig[0] == 'string':
        return sig[1]
    return None


def compare_script(path, facts, doc):
    prod = _prod_effects(doc)
    by_key = {_prod_key(node_id): node_id for node_id in prod}
    rows = []
    for fact in facts:
        key = _mine_key(fact)
        node_id = by_key.get(key)
        if node_id is None:
            rows.append({'path': path, 'effect': f'{key[0]}@{key[1]}',
                         'status': 'effect_missing_in_production',
                         'mine_attrs': len(fact['attrs'])})
            continue
        prod_effect = prod[node_id]
        mine_type = _mine_type(fact)
        prod_type = _prod_const_combo(_prod_attr(prod_effect, 'SetType'))
        if mine_type is None and prod_type is None:
            type_status = 'both_absent'
        elif mine_type == prod_type:
            type_status = 'type_agrees'
        elif mine_type and prod_type and set(mine_type) == set(prod_type):
            type_status = 'type_order_only'
        else:
            type_status = 'type_differs'
        mine_code = _mine_code(fact)
        prod_code = _prod_const_name(_prod_attr(prod_effect, 'SetCode'))
        if mine_code is None and prod_code is None:
            code_status = 'both_absent'
        elif mine_code == prod_code:
            code_status = 'code_agrees'
        else:
            code_status = 'code_differs'
        mine_sets = [a['set'] for a in fact['attrs']]
        prod_sets = [name for name, _sig in prod_effect['attrs']]
        rows.append({'path': path, 'effect': f'{key[0]}@{key[1]}',
                     'node_id': node_id,
                     'status': 'compared',
                     'type_status': type_status,
                     'code_status': code_status,
                     'attr_count_agrees': len(mine_sets) == len(prod_sets),
                     'attr_sequence_agrees': mine_sets == prod_sets,
                     'mine_type': list(mine_type) if mine_type else None,
                     'prod_type': list(prod_type) if prod_type else None,
                     'mine_code': mine_code, 'prod_code': prod_code,
                     'mine_attrs': len(mine_sets),
                     'prod_attrs': len(prod_sets)})
    prod_only = [node_id for node_id in prod
                 if _prod_key(node_id) not in {_mine_key(f) for f in facts}]
    for node_id in prod_only:
        rows.append({'path': path, 'effect': node_id,
                     'status': 'effect_missing_in_independent'})
    return rows


def summarize(rows):
    def tally(key):
        out = {}
        for row in rows:
            value = row.get(key, row['status'])
            out[str(value)] = out.get(str(value), 0) + 1
        return dict(sorted(out.items()))

    compared = [r for r in rows if r['status'] == 'compared']
    return {'effects_mine': len(rows) - sum(
                1 for r in rows if r['status'] == 'effect_missing_in_independent'),
            'effects_compared': len(compared),
            'statuses': tally('status'),
            'type_status': tally('type_status'),
            'code_status': tally('code_status'),
            'attr_count_agrees': sum(1 for r in compared
                                     if r['attr_count_agrees']),
            'attr_sequence_agrees': sum(1 for r in compared
                                        if r['attr_sequence_agrees'])}


def negative_drop_settype(src_loader, path='script/c10000.lua'):
    """删掉一条 SetType → 独立侧该效果的 type 必须消失。"""
    from second_impl import slice_effects
    src = src_loader(path)
    before = slice_effects.effect_facts(src)
    target = next(f for f in before if f['type_text'])
    stmt = next(a for a in target['attrs'] if a['set'] == 'SetType')
    mutated = src.replace(stmt['text'], 'e:SetType(0)', 1)
    after = slice_effects.effect_facts(mutated)
    detected = bool(before) and bool(after) and \
        any(f['type_text'] is None for f in after)
    return {'expected': 'type_disappears',
            'detected': detected,
            'before': {'type': target['type_text']},
            'after': {'types': [f['type_text'] for f in after]},
            'mutation': 'replace the SetType argument with 0'}


def negative_wrong_code(src_loader, path='script/c10000.lua'):
    """改 SetCode 常量 → 独立侧 code 必须随之改变。"""
    from second_impl import slice_effects
    src = src_loader(path)
    before = slice_effects.effect_facts(src)
    target = next(f for f in before if f['code_text'])
    mutated = src.replace(target['code_text'], 'EVENT_TO_GRAVE', 1)
    after = slice_effects.effect_facts(mutated)
    detected = any(f['code_text'] == 'EVENT_TO_GRAVE' for f in after) and \
        not any(f['code_text'] == target['code_text'] for f in after)
    return {'expected': 'code_changes',
            'detected': detected,
            'before': {'code': target['code_text']},
            'after': {'codes': [f['code_text'] for f in after]},
            'mutation': f'replace {target["code_text"]} with EVENT_TO_GRAVE'}


def negative_invent_effect(src_loader, path='script/c10000.lua'):
    """注入一个不存在的效果创建 → 独立侧必须多出一个效果。"""
    from second_impl import slice_effects
    src = src_loader(path)
    before = slice_effects.effect_facts(src)
    lines = src.splitlines()
    anchor = next(i for i, line in enumerate(lines)
                  if line.strip().startswith('function'))
    injected = lines[:anchor + 1] + ['\tlocal e9=Effect.CreateEffect(c)'] + \
        lines[anchor + 1:]
    after = slice_effects.effect_facts('\n'.join(injected) + '\n')
    detected = len(after) == len(before) + 1
    return {'expected': 'effect_count_increases',
            'detected': detected,
            'before': {'effects': len(before)},
            'after': {'effects': len(after)},
            'mutation': 'inject local e9=Effect.CreateEffect(c)'}
