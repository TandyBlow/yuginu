# -*- coding: utf-8 -*-
"""records_negatives — 方向审计要求的四类回归负控制。

每类都从一个真实记录（或真实源码）出发，注入**一个**具体错误，再看对应检查是否报错：

1. `wrong_receiver_kind`：把身份记录声称的种类换成另一个合法种类（Card ↔ Effect）。
   参数只能证明「名字有依据」，不能证明种类 → 必须变成 `receiver_grounded_only`，
   绝不能仍是 `agrees`；
2. `wrong_numeric_argument`：把依赖记录里的数字实参改掉 → 必须 `args_differ`；
3. `same_method_other_receiver`：源码里是 `Duel.X(...)`，记录声称的终点是
   `Card.X(...)`（同名方法、不同接收者）→ 必须 `endpoint_receiver_differs`；
4. `removed_record` / `invented_record`：删掉一条真实记录 / 塞一条没有源码位点的记录
   → 覆盖诊断的 `unrecorded_sites` / `records_without_site` 必须变化。

控制本身不做语义裁决：只回答「这个错误会不会被看见」。
"""
import copy

from . import full_pool_content, records_content, source_obligations


def _payload(record):
    return (record.get('representations') or [{}])[0].get('payload') or {}


def _mutate(record, patch):
    cloned = copy.deepcopy(record)
    patch(cloned['representations'][0]['payload'])
    return cloned


def _ident_status(path, record, view, names, returns):
    rows = full_pool_content.check_script(path, [record], view, names,
                                          lambda _p: None, {}, returns)
    return rows[0]['status']


def wrong_receiver_kind(path, record, view, names, returns):
    payload = _payload(record)
    claimed = payload.get('recv_kind')
    if record.get('obligation') != 'O-IDENT' or payload.get('rule_id') not in (
            'IR-PARAM-SELF', 'IR-PARAM-HANDLER', 'IR-ALIAS'):
        return {'name': 'wrong_receiver_kind', 'detected': False,
                'status': 'no_fixture', 'reason': 'not_a_grounding_rule'}
    base = _ident_status(path, record, view, names, returns)
    swapped = 'Effect' if claimed != 'Effect' else 'Card'
    mutated = _mutate(record, lambda p: p.update(recv_kind=swapped))
    observed = _ident_status(path, mutated, view, names, returns)
    return {'name': 'wrong_receiver_kind', 'before': claimed, 'after': swapped,
            'base_status': base, 'observed': observed,
            'detected': observed != 'agrees',
            'expected': 'not_agrees'}


def wrong_numeric_argument(path, record, view, names, returns):
    payload = _payload(record)
    args = payload.get('args') or []
    numeric = None
    for arg in args:
        literal = arg.get('literal')
        if isinstance(literal, (int, float)) and not isinstance(literal, bool):
            numeric = arg
            break
    if record.get('obligation') != 'O-DEP' or numeric is None:
        return {'name': 'wrong_numeric_argument', 'detected': False,
                'status': 'no_fixture', 'reason': 'no_numeric_argument'}
    mutated = _mutate(record, lambda p: [
        arg.update(literal=999) for arg in p.get('args') or []
        if arg.get('slot') == numeric.get('slot')])
    rows = full_pool_content.check_script(path, [mutated], view, names,
                                          lambda _p: None, {}, returns)
    return {'name': 'wrong_numeric_argument', 'before': numeric.get('literal'),
            'after': 999, 'observed': rows[0]['status'],
            'detected': rows[0]['status'] == 'args_differ',
            'expected': 'args_differ'}


def same_method_other_receiver(path, record, view, names, returns):
    payload = _payload(record)
    if record.get('obligation') != 'O-DEP':
        return {'name': 'same_method_other_receiver', 'detected': False,
                'status': 'no_fixture', 'reason': 'not_a_dependency_record'}
    expected = names.get(payload.get('target', {}).get('primitive_id'))
    if not expected or '.' not in expected:
        return {'name': 'same_method_other_receiver', 'detected': False,
                'status': 'no_fixture', 'reason': 'endpoint_without_receiver'}
    other = ('Card.' if not expected.startswith('Card.')
             else 'Duel.') + expected.split('.', 1)[1]
    mutated = _mutate(record, lambda p: p['target'].update(
        primitive_id='__swapped__'))
    # 用被调名直接替换期望终点：把 primitive_id 指向一个同名不同接收者的合同条目
    swapped_id = None
    for key, value in names.items():
        if value == other:
            swapped_id = key
            break
    if swapped_id is None:
        return {'name': 'same_method_other_receiver', 'detected': False,
                'status': 'no_fixture',
                'reason': 'no_contract_entry_with_same_method_other_receiver'}
    mutated = _mutate(record, lambda p: p['target'].update(
        primitive_id=swapped_id))
    rows = full_pool_content.check_script(path, [mutated], view, names,
                                          lambda _p: None, {}, returns)
    return {'name': 'same_method_other_receiver', 'before': expected,
            'after': other, 'observed': rows[0]['status'],
            'detected': rows[0]['status'] == 'endpoint_receiver_differs',
            'expected': 'endpoint_receiver_differs'}


def removed_record(path, records, view, names):
    if not records:
        return {'name': 'removed_record', 'detected': False,
                'status': 'no_fixture', 'reason': 'no_records'}
    sites = source_obligations.enumerate_sites(view)
    before = source_obligations.coverage(records, sites, names)
    # 只挑「覆盖诊断真正跟踪的族」，否则删掉也看不出来（O-REG 等族不在枚举范围）
    dropped = None
    dropped_key = None
    for record in records:
        family = record.get('obligation')
        if family not in sites or not sites[family]:
            continue
        key = source_obligations._identity_creation_key(record)             if family == 'O-IDENT' else source_obligations._record_key(record)
        if key is not None and key in sites[family]:
            dropped, dropped_key = record, key
            break
    if dropped is None:
        return {'name': 'removed_record', 'detected': False,
                'status': 'no_fixture', 'reason': 'no_enumerated_family_record'}
    family = dropped.get('obligation')
    key = dropped_key
    # 同一源码位点可能有多条记录（例如一个创建点对应多个使用点）：全删才算漏
    remaining = [r for r in records
                 if (source_obligations._identity_creation_key(r)
                     if family == 'O-IDENT'
                     else source_obligations._record_key(r)) != key]
    after = source_obligations.coverage(remaining, sites, names)
    before_count = before.get(family, {}).get('unrecorded_sites', 0)
    after_count = after.get(family, {}).get('unrecorded_sites', 0)
    return {'name': 'removed_record', 'obligation': family,
            'before_unrecorded': before_count,
            'after_unrecorded': after_count,
            'detected': after_count > before_count,
            'expected': 'unrecorded_sites_increase'}


def invented_record(path, records, view, names):
    sites = source_obligations.enumerate_sites(view)
    target_family = None
    for family, family_sites in sites.items():
        if family.startswith('_') or not family_sites:
            continue
        # 找一个「位点里没有这个名字」的语句位置：用同族位点序号 +1 制造不存在位点
        key = sorted(family_sites)[0]
        # 找一个「真实存在但没有该族位点」的语句序号；都占满就用越界序号
        indices = sorted({index for (name, index) in view['statements']
                          if name == key[0]})
        absent = [index for index in indices if (key[0], index) not in family_sites]
        forged_index = absent[0] if absent else (max(indices) + 1 if indices
                                                else key[1] + 1)
        forged_ptr = f"/functions/{key[0]}/body/body/{forged_index}/expr"
        forged = {'id': f'script/forged#{family}', 'obligation': family,
                  'evidence': {'source_ptr': forged_ptr},
                  'representations': [{'payload': {'rule_id': 'IR-LOCAL-CREATE',
                                                  'chain': [forged_ptr]}}]}
        before = source_obligations.coverage(records, sites, names)
        after = source_obligations.coverage(records + [forged], sites, names)
        before_count = before.get(family, {}).get('records_without_site', 0)
        after_count = after.get(family, {}).get('records_without_site', 0)
        return {'name': 'invented_record', 'obligation': family,
                'before_without_site': before_count,
                'after_without_site': after_count,
                'detected': after_count > before_count,
                'expected': 'records_without_site_increase'}
    return {'name': 'invented_record', 'detected': False,
            'status': 'no_fixture', 'reason': 'no_sites'}


def wrong_expr_slot(path, record, view, names, returns=None):
    """把「表达式实参」的槽号改掉：必须报实参不一致，不能继续算一致。"""
    payload = (record.get('representations') or [{}])[0].get('payload') or {}
    args = payload.get('args') or []
    index = next((i for i, item in enumerate(args)
                  if item.get('literal') is None
                  and item.get('value_kind') == 'expr'
                  and isinstance(item.get('slot'), int)), None)
    if index is None:
        return {'name': 'wrong_expr_slot', 'status': 'no_fixture',
                'detected': False, 'reason': 'no_expression_argument'}
    forged = copy.deepcopy(record)
    forged_args = forged['representations'][0]['payload']['args']
    forged_args[index]['slot'] = args[index]['slot'] + 1
    row = records_content.check_record(path, forged, view['index'], names)
    return {'name': 'wrong_expr_slot', 'detected': row['status'] != 'agrees',
            'observed': row['status'], 'expected': 'args_differ'}


def dropped_arguments(path, record, view, names, returns=None):
    """把记录里的实参全删掉：源码有实参时不能被当成一致。"""
    payload = (record.get('representations') or [{}])[0].get('payload') or {}
    if not payload.get('args'):
        return {'name': 'dropped_arguments', 'status': 'no_fixture',
                'detected': False, 'reason': 'no_declared_arguments'}
    forged = copy.deepcopy(record)
    forged['representations'][0]['payload']['args'] = []
    row = records_content.check_record(path, forged, view['index'], names)
    return {'name': 'dropped_arguments', 'detected': row['status'] != 'agrees',
            'observed': row['status'], 'expected': 'args_undeclared'}


def wrong_nil_argument(path, record, view, names, returns=None):
    """把声明的 nil 实参改成 1：必须报不一致。"""
    payload = (record.get('representations') or [{}])[0].get('payload') or {}
    args = payload.get('args') or []
    index = next((i for i, item in enumerate(args)
                  if item.get('value_kind') == 'lit'
                  and item.get('literal') is None
                  and isinstance(item.get('slot'), int)), None)
    if index is None:
        return {'name': 'wrong_nil_argument', 'status': 'no_fixture',
                'detected': False, 'reason': 'no_nil_argument'}
    forged = copy.deepcopy(record)
    forged['representations'][0]['payload']['args'][index]['literal'] = 1
    row = records_content.check_record(path, forged, view['index'], names)
    return {'name': 'wrong_nil_argument', 'detected': row['status'] != 'agrees',
            'observed': row['status'], 'expected': 'args_differ'}


def run(path, records, view, names, returns, limit=None):
    cases = {}
    ident = [r for r in records if r.get('obligation') == 'O-IDENT']
    dep = [r for r in records if r.get('obligation') == 'O-DEP']
    cases['removed_record'] = removed_record(path, records, view, names)
    cases['invented_record'] = invented_record(path, records, view, names)
    for record in ident:
        case = wrong_receiver_kind(path, record, view, names, returns)
        if case.get('status') != 'no_fixture':
            cases['wrong_receiver_kind'] = case
            break
    else:
        cases['wrong_receiver_kind'] = {'name': 'wrong_receiver_kind',
                                        'detected': False,
                                        'status': 'no_fixture',
                                        'reason': 'no_grounding_ident_record'}
    for record in dep:
        case = wrong_numeric_argument(path, record, view, names, returns)
        if case.get('status') != 'no_fixture':
            cases['wrong_numeric_argument'] = case
            break
    else:
        cases['wrong_numeric_argument'] = {
            'name': 'wrong_numeric_argument', 'detected': False,
            'status': 'no_fixture', 'reason': 'no_numeric_dependency_record'}
    for record in dep:
        case = same_method_other_receiver(path, record, view, names, returns)
        if case.get('status') != 'no_fixture':
            cases['same_method_other_receiver'] = case
            break
    else:
        cases['same_method_other_receiver'] = {
            'name': 'same_method_other_receiver', 'detected': False,
            'status': 'no_fixture',
            'reason': 'no_pair_with_same_method_other_receiver'}
    for record in dep:
        case = wrong_expr_slot(path, record, view, names, returns)
        if case.get('status') != 'no_fixture':
            cases['wrong_expr_slot'] = case
            break
    else:
        cases['wrong_expr_slot'] = {'name': 'wrong_expr_slot',
                                    'detected': False,
                                    'status': 'no_fixture',
                                    'reason': 'no_expression_argument'}
    for record in dep:
        case = dropped_arguments(path, record, view, names, returns)
        if case.get('status') != 'no_fixture':
            cases['dropped_arguments'] = case
            break
    else:
        cases['dropped_arguments'] = {'name': 'dropped_arguments',
                                      'detected': False,
                                      'status': 'no_fixture',
                                      'reason': 'no_declared_arguments'}
    for record in dep:
        case = wrong_nil_argument(path, record, view, names, returns)
        if case.get('status') != 'no_fixture':
            cases['wrong_nil_argument'] = case
            break
    else:
        cases['wrong_nil_argument'] = {'name': 'wrong_nil_argument',
                                       'detected': False,
                                       'status': 'no_fixture',
                                       'reason': 'no_nil_argument'}
    return cases
