# -*- coding: utf-8 -*-
"""O-DEP 记录内容对账的负控制。

三条控制都从**本来一致**的记录出发注入错误，看对账是否报出对应诊断：

1. `invent_endpoint`：把记录的终点 id 换成另一个合同条目（名字不同）→ 期望
   `endpoint_differs`；
2. `wrong_arg`：把记录声称的实参常量/名字改掉 → 期望 `args_differ`；
3. `corrupt_ptr`：把指针末端改成不存在的下标 → 期望定位失败（`statement_missing_*`
   / `path_not_comparable`）。

没有可注入素材时如实返回 `no_fixture`，不伪装检出。
"""
import copy


def _payload(record):
    return (record.get('representations') or [{}])[0].get('payload') or {}


def _mutate(record, mutate_payload):
    cloned = copy.deepcopy(record)
    mutate_payload(cloned['representations'][0]['payload'])
    return cloned


def negative_invent_endpoint(record, index, names, check):
    base = check('script/x.lua', record, index, names)
    payload = _payload(record)
    target = payload.get('target') or {}
    current = target.get('primitive_id')
    if base['status'] != 'agrees' or not current:
        return {'name': 'invent_endpoint', 'detected': False,
                'status': 'no_fixture', 'observed': base['status']}
    alternative = None
    for key, value in names.items():
        if key != current and value and value != names.get(current):
            alternative = key
            break
    if alternative is None:
        return {'name': 'invent_endpoint', 'detected': False,
                'status': 'no_fixture', 'reason': 'no_alternative_endpoint'}

    def patch(payload):
        payload['target']['primitive_id'] = alternative

    row = check('script/x.lua', _mutate(record, patch), index, names)
    return {'name': 'invent_endpoint', 'before': current, 'after': alternative,
            'expected': 'endpoint_differs',
            'detected': row['status'] == 'endpoint_differs',
            'observed': row['status']}


def negative_wrong_arg(record, index, names, check):
    base = check('script/x.lua', record, index, names)
    payload = _payload(record)
    args = payload.get('args') or []
    slot = next((arg for arg in args
                 if arg.get('literal') is not None
                 and arg.get('value_kind') in ('const_ref', 'name')), None)
    if base['status'] != 'agrees' or slot is None:
        return {'name': 'wrong_arg', 'detected': False,
                'status': 'no_fixture', 'observed': base['status']}

    def patch(payload):
        for arg in payload.get('args') or []:
            if arg.get('slot') == slot.get('slot'):
                arg['literal'] = str(arg['literal']) + '_X'

    row = check('script/x.lua', _mutate(record, patch), index, names)
    return {'name': 'wrong_arg', 'before': slot['literal'],
            'after': str(slot['literal']) + '_X', 'expected': 'args_differ',
            'detected': row['status'] == 'args_differ',
            'observed': row['status']}


def negative_corrupt_ptr(record, index, names, check):
    base = check('script/x.lua', record, index, names)
    if base['status'] != 'agrees':
        return {'name': 'corrupt_ptr', 'detected': False,
                'status': 'no_fixture', 'observed': base['status']}
    ptr = record['evidence']['source_ptr']
    mutated = copy.deepcopy(record)
    mutated['evidence']['source_ptr'] = ptr.rstrip('/') + '/999'
    row = check('script/x.lua', mutated, index, names)
    return {'name': 'corrupt_ptr', 'before': ptr,
            'after': mutated['evidence']['source_ptr'],
            'expected': 'location_failure',
            'detected': row['status'] in ('statement_missing_in_independent',
                                          'not_statement_scoped',
                                          'path_not_comparable'),
            'observed': row['status']}


def run_negatives(path, records, index, names, check):
    cases = {}
    dep = [r for r in records if r.get('obligation') == 'O-DEP'
           and check(path, r, index, names)['status'] == 'agrees']
    for name, factory in (('invent_endpoint', negative_invent_endpoint),
                          ('wrong_arg', negative_wrong_arg),
                          ('corrupt_ptr', negative_corrupt_ptr)):
        case = None
        for record in dep:
            case = factory(record, index, names, check)
            if case.get('status') != 'no_fixture':
                break
        if case is None:
            case = {'name': name, 'detected': False, 'status': 'no_fixture',
                    'reason': 'no_dep_record'}
        cases[f'{name}@{path}'] = case
    return cases
