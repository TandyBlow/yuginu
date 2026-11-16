# -*- coding: utf-8 -*-
"""source_obligations — 从源码独立枚举「应该有记录的位点」，再与记录对照。

这是**覆盖诊断**，不是验收判据：某个源码位点没有对应记录，可能是合同的认领规则
（L3 / A-2 未定）不认它，也可能是记录漏了。本模块只如实报数：

- `unrecorded_source_site`：源码里有这个位点，但交付里没有对应义务的记录；
- `record_without_source_site`：记录指向的语句在源码里根本没有该义务的位点（可能是
  凭空记录，也可能是我的位点枚举口径太窄——两种情况都报出来人工看）。

枚举口径（写死在代码里，可复核）：
- 效果创建：`Effect.CreateEffect(...)` 调用（含方法式 `x:CreateEffect`）；
- 注册：`...:RegisterEffect(...)`；
- 角色装配：`SetCondition` / `SetCost` / `SetTarget` / `SetOperation` / `SetValue` /
  `SetCountLimit` / `SetReset` / `SetCode`（`SetType` 只作触发码类型证据）；
- 任意调用（O-DEP 的载体）：语句里含至少一次调用。

位点按 (函数名, 语句序号) 归并——记录指针也按这两级定位，所以比较与书写路径无关。
"""
from second_impl import slice_effects_ast

from . import records_content


def _calls(node):
    """递归收集调用，**包括**语句内部函数字面量体里的调用。

    记录指针可以指向外层语句（例如 `return function() ... end`），而调用在里面；
    只收集外层会把这种位点漏掉。
    """
    rows = []

    def walk(current):
        if isinstance(current, list):
            for item in current:
                walk(item)
            return
        if not isinstance(current, dict):
            return
        if current.get('kind') in ('call', 'invoke'):
            rows.append(current)
        for value in current.values():
            if isinstance(value, (dict, list)):
                walk(value)

    walk(node)
    return rows


def _endpoint(call):
    return records_content._call_endpoint(call)


# 合同 criteria「O-OPERATION 载荷」：函数回调按角色装配，标量/表达式载荷走
# `value_expression`。因此 `SetValue(字面量)` 归 `O-DECL-ATTR`，不算 `O-OPERATION`
# 位点；`SetValue(函数引用/表达式)` 算。早前不分种类会把字面量算成缺口（已改）。
ROLE_FAMILIES = {
    'SetCondition': 'O-CONDITION',
    'SetCost': 'O-COST',
    'SetTarget': 'O-TARGET',
    'SetOperation': 'O-OPERATION',
    'SetValue': 'O-OPERATION',
    'SetCountLimit': 'O-LIMIT',
    'SetReset': 'O-DURATION',
    'SetCode': 'O-TRIGGER',
}


def _first_arg(call):
    args = call.get('args') or []
    return args[0] if args and isinstance(args[0], dict) else None


LITERAL_KINDS = ('number', 'string', 'boolean', 'nil', 'bool')


def _literal_arg(call):
    arg = _first_arg(call)
    return isinstance(arg, dict) and arg.get('kind') in LITERAL_KINDS


HANDLER_METHODS = ('SetCondition', 'SetCost', 'SetTarget', 'SetOperation',
                   'SetValue')


def _handler_site(view, call):
    """处理函数位点：本文件函数引用或内联闭包算角色绑定；
    库函数引用/表达式/字面量按合同走 decl slot（`O-DECL-ATTR`）。"""
    arg = _first_arg(call)
    if not isinstance(arg, dict):
        return False
    if arg.get('kind') == 'function':
        return True
    text = arg.get('text') or arg.get('name')
    return isinstance(text, str) and text in view['functions']


def enumerate_sites(view):
    """→ {family: {(函数名, 语句序号)}}。

    只枚举**记录与源码位点能直接对上**的族：角色装配各义务、触发码、效果创建、任意调用。
    `O-REG` 是「每个效果一条」，要先把效果变量连到注册语句（数据流），本轮不做，故不枚举。
    """
    sites = {'O-IDENT': set(), 'O-DEP': set()}
    for family in set(ROLE_FAMILIES.values()):
        sites[family] = set()
    for (name, index), statement in view['statements'].items():
        calls = _calls(statement)
        if calls:
            sites['O-DEP'].add((name, index))
            sites.setdefault('_dep_endpoints', {})[(name, index)] =                 [_endpoint(call) for call in calls if _endpoint(call)]
        for call in calls:
            endpoint = _endpoint(call)
            method = endpoint.split('.')[-1] if endpoint else ''
            if method == 'CreateEffect' or endpoint == 'Effect.CreateEffect':
                sites['O-IDENT'].add((name, index))
            # 注册点不在此枚举：O-REG 是逐效果记录，需要变量流才能对上注册语句
            family = ROLE_FAMILIES.get(method)
            if family == 'O-OPERATION' and method == 'SetValue'                     and _literal_arg(call):
                family = None
            if family and (method not in HANDLER_METHODS
                           or _handler_site(view, call)):
                sites[family].add((name, index))
    return sites


def _record_key(record):
    parts = ((record.get('evidence') or {}).get('source_ptr') or '') \
        .lstrip('/').split('/')
    if len(parts) >= 5 and parts[0] == 'functions' and parts[2] == 'body' and \
            parts[3] == 'body':
        try:
            return (parts[1], int(parts[4]))
        except ValueError:
            return None
    return None


def _identity_creation_key(record):
    """O-IDENT 的创建位点在 `chain[0]`（使用点记录也指向它）；其余规则不看。"""
    payload = (record.get('representations') or [{}])[0].get('payload') or {}
    if payload.get('rule_id') != 'IR-LOCAL-CREATE':
        return None
    chain = payload.get('chain') or []
    if not chain:
        return None
    return _record_key({'evidence': {'source_ptr': chain[0]}})


def coverage(records, sites, names=None):
    """→ 覆盖诊断：每个义务的位点数、已记录位点数、未记录位点、无源码位点的记录。

    给了 `names`（合同终点名表）时，把 O-DEP 的未记录位点再分成「位点里含合同终点」
    与「只含合同外终点」两类——后者在 Q10 未定前本来就不该被认领。
    """
    by_obligation = {}
    for record in records:
        obligation = record.get('obligation')
        key = _identity_creation_key(record) if obligation == 'O-IDENT'             else _record_key(record)
        if key is None:
            continue
        bucket = by_obligation.setdefault(obligation, set())
        bucket.add(key)
    result = {}
    for family, family_sites in sites.items():
        if family.startswith('_'):
            continue
        recorded = by_obligation.get(family, set())
        uncovered = sorted(family_sites - recorded)
        extra = sorted(recorded - family_sites)
        entry = {'sites': len(family_sites),
                 'recorded': len(family_sites & recorded),
                 'unrecorded_sites': len(uncovered),
                 'unrecorded_sample': [f'{name}#{index}'
                                       for name, index in uncovered[:5]],
                 'records_without_site': len(extra),
                 'records_without_site_sample':
                     [f'{name}#{index}' for name, index in extra[:5]]}
        if family == 'O-DEP' and names is not None:
            contract = set(names.values())
            with_contract = 0
            for name, index in uncovered:
                endpoints = sites.get('_dep_endpoints', {}).get((name, index), [])
                if any(endpoint in contract for endpoint in endpoints):
                    with_contract += 1
            entry['unrecorded_with_contract_endpoint'] = with_contract
            entry['unrecorded_without_contract_endpoint'] =                 len(uncovered) - with_contract
        result[family] = entry
    return result


def summarize(rows):
    """rows：每个脚本的 coverage() 结果 → 合计。"""
    totals = {}
    for row in rows:
        for family, counts in row.items():
            acc = totals.setdefault(family, {'sites': 0, 'recorded': 0,
                                             'unrecorded_sites': 0,
                                             'records_without_site': 0})
            for key in acc:
                acc[key] += counts[key]
    return dict(sorted(totals.items()))
