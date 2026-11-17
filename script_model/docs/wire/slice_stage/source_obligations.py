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
- 依赖（O-DEP 的载体）：语句里含至少一次调用，且这些调用不全是合同的「动作/提示」
  终点（`kind ∈ engine_action|engine_action_wired|engine_hint`）——那些由 O-ACTION 或
  O-REPR-STRUCT 覆盖。只含合同外终点的语句单列 `O-DEP@non_contract`，属 Q10 范围。

位点按 (函数名, 语句序号) 归并——记录指针也按这两级定位，所以比较与书写路径无关。
"""
import json
import pathlib

from second_impl import slice_effects_ast

from . import records_content

CONTRACT_DIR = pathlib.Path(__file__).resolve().parents[1] / 'closure_contract'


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

# 合同的 `primitive_contract.json` 用 `kind` 给每条终点定性。O-ACTION 与
# O-REPR-STRUCT 覆盖「动作/提示」，O-DEP 只覆盖目标可解析的依赖调用。因此一句话里
# 只有动作/提示终点时，它不是依赖位点（早前按「任何含调用的语句」枚举，把这类位点
# 全算成依赖缺口，是口径错误）。
# 合同把动作明确分给 O-ACTION（criteria: PayLPCost/SendtoGrave 是 O-ACTION 的目标），
# 所以只含动作终点的语句不是依赖位点。其余终点仍算依赖位点，若由别的义务覆盖
# （创建→O-IDENT、注册→O-REG、装配→O-DECL-ATTR/角色族）在统计时单独归因，
# 不在枚举阶段悄悄剔除——否则「缺口」会被口径吃掉。
NON_DEP_KINDS = ('engine_action', 'engine_action_wired')

# 终点 kind → 该语句上「可能已由别的义务覆盖」的标签（仅用于统计归因）。
COVERED_BY = {'engine_factory': 'creation', 'engine_register': 'registration',
              'engine_assembly': 'assembly', 'engine_hint': 'hint'}
ACTION_KINDS = ('engine_action', 'engine_action_wired')


# 引擎/库命名空间：这些根名下的调用，目标在合同里直接查得到；其余根名是脚本内
# 产生出来的值（局部/参数），要解析它们就得有依赖记录。
ENGINE_ROOTS = {'Duel', 'Effect', 'Card', 'Group', 'aux', 'Auxiliary', 'bit',
                'table', 'string', 'math', 'debug', 'os'}


def _receiver_root(endpoint):
    if not endpoint or '.' not in endpoint:
        return None
    return endpoint.split('.')[0]


def endpoint_class(endpoint, kinds):
    """调用在依赖口径下的分类，四选一（判据见模块说明）。"""
    kind = kind_of(endpoint, kinds)
    if kind is not None:
        return 'non_dep' if kind in NON_DEP_KINDS else 'dep_contract'
    root = _receiver_root(endpoint)
    if root is None or root not in ENGINE_ROOTS:
        return 'dep_local_endpoint'
    return 'outside_contract_namespace'


def endpoint_kinds():
    """合同终点名 → kind（只读合同，不读生产实现）。"""
    data = json.loads((CONTRACT_DIR / 'primitive_contract.json')
                      .read_text('utf-8'))
    out = {}
    for entry in data.get('engine_endpoints') or []:
        head = (entry.get('sig') or '').split('(')[0].strip()
        name = head.split(':')[-1] if ':' in head else head
        kind = entry.get('kind')
        for alias in (name, name.split('.')[-1]):
            out.setdefault(alias, kind)
        out[entry.get('id')] = kind
    return out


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


def enumerate_sites(view, kinds=None):
    """→ {family: {(函数名, 语句序号)}}。

    只枚举**记录与源码位点能直接对上**的族：角色装配各义务、触发码、效果创建、注册、依赖调用。

    `O-REG` 的位点是「注册语句」本身：合同要求每个被注册的效果有一条注册记录，记录里
    写着 `registration.call_ptr`，所以两边能直接对上，不需要先做变量流分析。
    接收者是不是效果对象由身份证明单独管（见 `clone-creation-identity-v1.md`），
    这里不混进来。
    """
    kinds = endpoint_kinds() if kinds is None else kinds
    sites = {'O-IDENT': set(), 'O-REG': set(), 'O-DEP': set(),
             'O-DEP@local_endpoint': set(),
             'O-DEP@non_contract': set(), '_dep_endpoints': {},
             '_dep_covered': {}}
    for family in set(ROLE_FAMILIES.values()):
        sites[family] = set()
    for (name, index), statement in view['statements'].items():
        calls = _calls(statement)
        if calls:
            endpoints = [endpoint for endpoint in
                         (_endpoint(call) for call in calls) if endpoint]
            sites['_dep_endpoints'][(name, index)] = endpoints
            contract_hits = [endpoint for endpoint in endpoints
                             if kind_of(endpoint, kinds) is not None]
            classes = [endpoint_class(endpoint, kinds)
                       for endpoint in endpoints]
            if 'dep_contract' in classes:
                sites['O-DEP'].add((name, index))
                covered = set()
                for endpoint, klass in zip(endpoints, classes):
                    if klass != 'dep_contract':
                        continue
                    label = COVERED_BY.get(kind_of(endpoint, kinds))
                    covered.add(label or 'dependency_read')
                sites['_dep_covered'][(name, index)] = sorted(covered)
            elif 'dep_local_endpoint' in classes:
                sites['O-DEP@local_endpoint'].add((name, index))
            elif 'outside_contract_namespace' in classes:
                sites['O-DEP@non_contract'].add((name, index))
        for call in calls:
            endpoint = _endpoint(call)
            method = endpoint.split('.')[-1] if endpoint else ''
            if method == 'CreateEffect' or endpoint == 'Effect.CreateEffect':
                sites['O-IDENT'].add((name, index))
            if method == 'RegisterEffect':
                sites['O-REG'].add((name, index))
            family = ROLE_FAMILIES.get(method)
            if family == 'O-OPERATION' and method == 'SetValue'                     and _literal_arg(call):
                family = None
            if family and (method not in HANDLER_METHODS
                           or _handler_site(view, call)):
                sites[family].add((name, index))
    return sites


def kind_of(endpoint, kinds):
    """终点名 → 合同 kind；不在合同里返回 None。"""
    if endpoint in kinds:
        return kinds[endpoint]
    method = endpoint.split('.')[-1]
    return kinds.get(method)


def _record_key(record):
    ptr = (record.get('evidence') or {}).get('source_ptr') or ''
    if record.get('obligation') == 'O-REG':
        payload = (record.get('representations') or [{}])[0].get('payload') or {}
        # 注册记录的位点是「注册语句」，不是它的键（键可能是创建点或 /effects/N）
        ptr = ((payload.get('registration') or {}).get('call_ptr')) or ptr
    return _statement_key(ptr)


def _statement_key(ptr):
    """指针 → (函数名, 顶层语句序号)；取**最外层**的 `body/body/<n>`。"""
    parts = (ptr or '').lstrip('/').split('/')
    if len(parts) < 5 or parts[0] != 'functions':
        return None
    for position in range(len(parts) - 1):
        if parts[position] == 'body' and parts[position + 1] == 'body':
            try:
                return (parts[1], int(parts[position + 2]))
            except (IndexError, ValueError):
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
        if family == 'O-DEP':
            covered = {}
            for name, index in uncovered:
                labels = sites.get('_dep_covered', {}).get((name, index)) or                     ['dependency_read']
                for label in labels:
                    covered[label] = covered.get(label, 0) + 1
            entry['unrecorded_by_kind'] = dict(sorted(covered.items()))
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
