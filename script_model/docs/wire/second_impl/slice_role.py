# -*- coding: utf-8 -*-
"""slice_role — 独立解析「位点所在函数扮演什么角色」（handler 关系）。

为什么需要：`Duel.CalculateDamage(...)` 这类引擎调用的语义不是孤立的，它落在
哪个函数里、那个函数又被装配成哪个效果的哪个角色（条件/代价/目标/处理/值），
决定了它在卡牌上的作用。这条关系可以只凭源码建立：

1. 找到位点所在函数（词法归属）；
2. 在整份脚本里找 `eN:SetCondition/SetCost/SetTarget/SetOperation/SetValue/
   SetReplaceCode/SetDeclareCost(f)` 这样的装配调用；
3. 把装配目标名解析到函数（同脚本定义），得到 函数 → (效果变量, 角色) 的映射；
4. 位点 → 函数 → (效果变量, 角色)。

不读生产产物；不做闭包/别名传播（装配目标必须是直接写出的函数名）。
"""
from . import lua_parse_stmt

ROLE_METHODS = {
    'SetCondition': 'condition',
    'SetCost': 'cost',
    'SetTarget': 'target',
    'SetOperation': 'operation',
    'SetValue': 'value',
    'SetReplaceCode': 'replace_code',
    'SetDeclareCost': 'declare_cost',
}


def _handler_name(node):
    """装配实参 → 函数名（`s.fop` / `Auxiliary.X` / 裸 `f`）。"""
    if not isinstance(node, dict):
        return None
    if node.get('kind') == 'name':
        return node.get('name')
    if node.get('kind') == 'field':
        obj = node.get('obj') or {}
        if obj.get('kind') == 'name':
            return f"{obj.get('name')}.{node.get('name')}"
    return None


def _walk_calls(node, out):
    """收集全部调用节点（语句/表达式/块内都算）。"""
    if isinstance(node, list):
        for item in node:
            _walk_calls(item, out)
        return
    if not isinstance(node, dict):
        return
    if node.get('kind') in ('call', 'invoke'):
        out.append(node)
    for key, value in node.items():
        if key != 'text':
            _walk_calls(value, out)


def _function_bodies(node, current, out):
    """递归收集 (所在函数短名, 节点)。顶层语句的函数名为 None。"""
    if isinstance(node, list):
        for item in node:
            _function_bodies(item, current, out)
        return
    if not isinstance(node, dict):
        return
    kind = node.get('kind')
    if kind in ('function_def', 'local_function'):
        name = (node.get('name') or '').split('.')[-1]
        for stmt in node.get('body') or []:  # 只看函数体，避免重复遍历
            _function_bodies(stmt, name, out)
        return
    if kind == 'assign':
        values = node.get('values') or []
        if values and values[0].get('kind') == 'function':
            name = _target_name(node.get('targets', [{}])[0]).split('.')[-1]
            for stmt in values[0].get('body') or []:
                _function_bodies(stmt, name, out)
            return
    out.append((current, node))


def _target_name(node):
    if not isinstance(node, dict):
        return ''
    if node.get('kind') == 'name':
        return node.get('name') or ''
    if node.get('kind') == 'field':
        return f"{_target_name(node.get('obj'))}.{node.get('name')}"
    return ''


def wirings(src):
    """整份脚本的装配关系：{被装配函数短名: [装配事实]}。

    每条装配事实带 `scope`＝装配调用所在的词法函数（顶层为 None），因为同一个
    脚本里 `e2` 可能在多个函数里各创建一次，只有 (效果变量, scope) 才是身份。
    """
    body = lua_parse_stmt.parse(src)
    pairs = []
    _function_bodies(body, None, pairs)
    out = {}
    for scope, node in pairs:
        calls = []
        _walk_calls(node, calls)
        for call in calls:
            if call.get('kind') != 'invoke':
                continue
            role = ROLE_METHODS.get(call.get('method'))
            if role is None:
                continue
            obj = call.get('obj') or {}
            if obj.get('kind') != 'name':
                continue
            args = call.get('args') or []
            name = _handler_name(args[0]) if args else None
            if not name:
                continue
            entry = {'effect_var': obj.get('name'), 'role': role,
                     'scope': scope, 'line': call.get('line'), 'target': name,
                     'text': call.get('text')}
            bucket = out.setdefault(name.split('.')[-1], [])
            if entry not in bucket:
                bucket.append(entry)
    return out


def role_facts(path, src, sites):
    """位点 + 其所在函数的装配角色。"""
    mapping = wirings(src)
    rows = []
    for site in sites:
        function = site.get('function')
        short = function.split('.')[-1] if function else None
        roles = mapping.get(short, []) if short else []
        rows.append({
            'line': site['line'],
            'function': function,
            'params': site.get('params'),
            'method': site.get('method'),
            'receiver': site.get('receiver'),
            'args': [a['text'] for a in site.get('args') or []],
            'in_condition': site.get('in_condition'),
            'roles': roles,
            'role_count': len(roles)})
    return rows


def summarize(rows):
    counts = {}
    for row in rows:
        key = ','.join(sorted({r['role'] for r in row['roles']})) or 'unwired'
        counts[key] = counts.get(key, 0) + 1
    return {'sites': len(rows), 'role_sets': dict(sorted(counts.items()))}
