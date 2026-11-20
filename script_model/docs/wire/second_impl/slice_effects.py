# -*- coding: utf-8 -*-
"""slice_effects — 独立解析「效果对象及其装配属性」（G-trigger 族的前置事实）。

族问题的实质：触发语义由 `SetType`（效果类型组合）+ `SetCode`（事件/效果码）
共同决定，而这两条装配必须落到**同一个效果对象**上。要判断生产是否忠实，先要
只凭源码把「哪个效果对象被装配了哪些属性」独立算出来。

效果对象的认定用**源码用法**作根据，不抄任何名单：
1. `x = Effect.CreateEffect(...)` → 创建；
2. `x = y:Clone()` 且 y 是同作用域里更早认定的效果变量 → 克隆（不是效果则不算，
   例如 `sg = sg1:Clone()` 是组的克隆）；
3. `x = f(...)`（其它调用）且 x 在同作用域内被 `:SetXxx`/`:RegisterEffect` 使用
   → 由辅助函数创建（helper_created），来源文本照录；
4. 同一作用域里同名变量多次创建 → 按出现顺序编号（第 2 次起记序号 2），
   与生产 `e2#2` 的编号口径对齐；
5. 属性归属：某次创建之后、下次同名创建之前的 `Set*` 调用，属于该次创建。

只读源码，不查合同表、不判定合法性。
"""
from . import lua_parse_stmt, slice_effects_ast as ast_mod
from . import slice_effects_helper as helper_mod

EFFECT_OBJECT_FACTORY = 'Effect.CreateEffect'


def effect_facts(src, path=None, loader=None, index=None, ast=None):
    """逐脚本 → 效果对象事实列表（含装配属性与身份）。

    `path`/`loader` 用于把辅助构造函数解析到定义（判定它是否返回效果对象）；
    不给时只认 `Effect.CreateEffect` 与同作用域已认定效果的 `Clone()`。
    """
    pairs = []
    ast_mod._walk(ast if ast is not None else lua_parse_stmt.parse(src),
                  pairs, None)
    cache = {}
    candidates = []
    for scope, stmt in pairs:
        names, values = ast_mod._assigned(stmt)
        if len(names) != 1 or len(values) != 1:
            continue
        candidates.append({'scope': scope, 'var': names[0],
                           'line': stmt.get('line') or 0,
                           'value': values[0]})
    seen_effects = {}
    creations = []
    for cand in sorted(candidates, key=lambda c: c['line']):
        scope, var, value = cand['scope'], cand['var'], cand['value']
        known = seen_effects.setdefault(scope, set())
        if ast_mod._is_create(value) and not _is_static_clone(value):
            origin = 'create'
        elif ast_mod._is_create(value) and _is_static_clone(value):
            origin = 'clone'
        elif ast_mod._clone_of(value) in known:
            origin = 'clone'
        elif path and (index or loader) and helper_mod.returns_effect(
                path, value, loader, cache, index):
            origin = 'helper_created'
        else:
            continue
        known.add(var)
        creations.append(dict(cand, origin=origin,
                              creation_text=ast_mod._call_text(value)))
    ordinals = {}
    for creation in creations:
        key = (creation['scope'], creation['var'])
        ordinals[key] = ordinals.get(key, 0) + 1
        creation['ordinal'] = ordinals[key]
    facts = []
    for index, creation in enumerate(creations):
        scope, var, line = creation['scope'], creation['var'], creation['line']
        next_line = next((c['line'] for c in creations[index + 1:]
                          if c['scope'] == scope and c['var'] == var), None)
        attrs = []
        for other_scope, stmt in pairs:
            if other_scope != scope:
                continue
            calls = []
            ast_mod._calls(stmt, calls)
            for call in calls:
                if call.get('kind') != 'invoke':
                    continue
                method = call.get('method') or ''
                if not method.startswith('Set'):
                    continue
                obj = call.get('obj') or {}
                if obj.get('kind') != 'name' or obj.get('name') != var:
                    continue
                call_line = call.get('line') or 0
                if call_line < line or (next_line and call_line >= next_line):
                    continue
                entry = {'set': method, 'line': call_line,
                         'arg_texts': [a.get('text') for a in
                                       (call.get('args') or [])],
                         'text': call.get('text')}
                if entry not in attrs:
                    attrs.append(entry)
        attrs.sort(key=lambda a: a['line'])
        facts.append({'effect_var': var, 'ordinal': creation['ordinal'],
                      'scope': scope, 'origin': creation['origin'],
                      'creation_line': line,
                      'creation_text': creation['creation_text'],
                      'attrs': attrs,
                      'type_text': _first(attrs, 'SetType'),
                      'code_text': _first(attrs, 'SetCode')})
    return facts


def _is_static_clone(value):
    """`Effect.Clone(x)` 是克隆，`Effect.CreateEffect(x)` 是创建。"""
    callee = (value or {}).get('callee') or {}
    return callee.get('name') == 'Clone'


def _first(attrs, method):
    for attr in attrs:
        if attr['set'] == method:
            return (attr['arg_texts'] or [None])[0]
    return None


def node_label(fact):
    """与生产 node_id 对齐的标签：`e1` / `e2#2` / `e1@spop`。"""
    var = fact['effect_var']
    if fact.get('ordinal', 1) > 1:
        var = f"{var}#{fact['ordinal']}"
    if fact['scope'] not in (None, 'initial_effect'):
        var = f"{var}@{fact['scope']}"
    return var


def summarize(facts):
    counts = {'effects': len(facts), 'with_type': 0, 'with_code': 0}
    origins = {}
    for fact in facts:
        if fact['type_text']:
            counts['with_type'] += 1
        if fact['code_text']:
            counts['with_code'] += 1
        origins[fact['origin']] = origins.get(fact['origin'], 0) + 1
    counts['origins'] = dict(sorted(origins.items()))
    return counts
