# -*- coding: utf-8 -*-
"""slice_binding — 独立提取「函数形参与局部别名绑定」（身份语义的源码侧事实）。

为什么单独一片：触发/条件/动作判定都依赖「谁是效果、谁是卡、谁是玩家」。生产侧对
身份的表达只有形参表与少量规则；本片先只凭源码把两类事实算出来：

1. **形参**：名字、顺序、个数、是否 `...`（变长）；
2. **局部别名**：函数体里 `local x = <表达式>` 的绑定，记录目标名与右值的形态
   （方法调用 / 普通调用 / 名字 / 常量），不做任何语义推断。

形参可与生产 `functions[].params` 直接对账；变长标记与别名结构在生产侧没有对应
字段，这是**表示覆盖**的测量，不是对错判断。
"""
from . import lua_parse_stmt, slice_effects_ast as ast_mod


def _params(fn):
    return list(fn.get('params') or [])


def _vararg(fn):
    return bool(fn.get('vararg')) or '...' in _params(fn)


def _target_text(node):
    if isinstance(node, str):
        return node
    return ast_mod._target_text(node)


def function_signatures(src):
    """顶层函数 → {params, vararg}。"""
    out = {}
    for stmt in lua_parse_stmt.parse(src):
        if stmt.get('kind') in ('function_def', 'local_function'):
            out[stmt.get('name') or ''] = {
                'params': _params(stmt), 'vararg': _vararg(stmt)}
            continue
        if stmt.get('kind') == 'assign':
            values = stmt.get('values') or []
            if len(values) == 1 and values[0].get('kind') in ('function',
                                                              'function_def'):
                name = _target_text((stmt.get('targets') or [{}])[0])
                out[name] = {'params': _params(values[0]),
                             'vararg': _vararg(values[0])}
    return out


def _rhs_kind(value):
    kind = (value or {}).get('kind')
    if kind == 'invoke':
        return 'invoke'
    if kind == 'call':
        return 'call'
    if kind == 'name':
        return 'name'
    if kind == 'field':
        return 'field'
    if kind == 'index':
        return 'index'
    if kind in ('number', 'string', 'literal'):
        return 'literal'
    return str(kind)


def local_aliases(src):
    """→ 每个函数里的局部绑定列表：目标名、右值形态、右值文本、行号。"""
    out = {}
    pairs = []
    ast_mod._walk(lua_parse_stmt.parse(src), pairs, None)
    for scope, stmt in pairs:
        names, values = ast_mod._assigned(stmt)
        if not names or len(values) != 1:
            continue
        rows = out.setdefault(scope, [])
        rows.append({'target': names[0], 'rhs_kind': _rhs_kind(values[0]),
                     'rhs_text': values[0].get('text') or '',
                     'line': stmt.get('line') or 0})
    return out


def summarize(signatures, aliases):
    params = sum(len(s['params']) for s in signatures.values())
    vararg = sum(1 for s in signatures.values() if s['vararg'])
    kinds = {}
    count = 0
    for rows in aliases.values():
        for row in rows:
            kinds[row['rhs_kind']] = kinds.get(row['rhs_kind'], 0) + 1
            count += 1
    return {'functions': len(signatures), 'params': params,
            'vararg_functions': vararg, 'aliases': count,
            'alias_rhs_kinds': dict(sorted(kinds.items()))}
