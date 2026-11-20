# -*- coding: utf-8 -*-
"""角色绑定记录（O-CONDITION/COST/TARGET/OPERATION/LIMIT/DURATION）的负控制。

三条控制从本来一致的记录出发注入错误：

1. `invent_role_function`：把记录声称的绑定函数换成同文件里的另一个函数名 →
   期望 `role_argument_differs`；
2. `wrong_params`：改掉声明的第一个参数名 → 期望 `params_differ`；
3. `wrong_script_sha`：改掉记录里的源码 sha256 → 期望 `script_sha256_differs`。

值声明形态（`SetValue(<常量>)`）没有 `definition`，用 `wrong_value` 改常量。
没有可注入素材时如实返回 `no_fixture`。
"""
import copy


def _payload(record):
    return (record.get('representations') or [{}])[0].get('payload') or {}


def _mutate(record, patch):
    cloned = copy.deepcopy(record)
    patch(cloned['representations'][0]['payload'])
    return cloned


def _alternative(functions, current):
    for name in sorted(functions):
        if name != current:
            return name
    return None


def negative_invent_role_function(record, index, sources, funcs_cache, check):
    base = check('script/x.lua', record, index, sources, funcs_cache)
    payload = _payload(record)
    definition = payload.get('definition') or {}
    if base['status'] != 'agrees' or not definition:
        return {'name': 'invent_role_function', 'detected': False,
                'status': 'no_fixture', 'observed': base['status']}
    from . import records_role
    src = sources(definition.get('path'))
    functions = records_role._functions_in(src, funcs_cache,
                                           definition.get('path'))
    alternative = _alternative(functions, definition.get('function'))
    if alternative is None:
        return {'name': 'invent_role_function', 'detected': False,
                'status': 'no_fixture', 'reason': 'no_alternative_function'}
    row = check('script/x.lua',
                _mutate(record, lambda p: p['definition'].update(
                    function=alternative)), index, sources, funcs_cache)
    return {'name': 'invent_role_function',
            'before': definition.get('function'), 'after': alternative,
            'expected': 'role_argument_differs',
            'detected': row['status'] == 'role_argument_differs',
            'observed': row['status']}


def negative_wrong_params(record, index, sources, funcs_cache, check):
    base = check('script/x.lua', record, index, sources, funcs_cache)
    payload = _payload(record)
    params = payload.get('params') or []
    if base['status'] != 'agrees' or not params:
        return {'name': 'wrong_params', 'detected': False,
                'status': 'no_fixture', 'observed': base['status']}

    def patch(payload):
        payload['params'] = ['invented'] + list(params[1:])

    row = check('script/x.lua', _mutate(record, patch), index, sources,
                funcs_cache)
    return {'name': 'wrong_params', 'before': params[0], 'after': 'invented',
            'expected': 'params_differ',
            'detected': row['status'] == 'params_differ',
            'observed': row['status']}


def negative_wrong_script_sha(record, index, sources, funcs_cache, check):
    base = check('script/x.lua', record, index, sources, funcs_cache)
    payload = _payload(record)
    definition = payload.get('definition') or {}
    sha = definition.get('script_sha256')
    if base['status'] != 'agrees' or not sha:
        return {'name': 'wrong_script_sha', 'detected': False,
                'status': 'no_fixture', 'observed': base['status']}
    flipped = ('0' if sha[0] != '0' else '1') + sha[1:]
    row = check('script/x.lua',
                _mutate(record, lambda p: p['definition'].update(
                    script_sha256=flipped)), index, sources, funcs_cache)
    return {'name': 'wrong_script_sha', 'before': sha, 'after': flipped,
            'expected': 'script_sha256_differs',
            'detected': row['status'] == 'script_sha256_differs',
            'observed': row['status']}


def negative_wrong_value(record, index, sources, funcs_cache, check):
    base = check('script/x.lua', record, index, sources, funcs_cache)
    payload = _payload(record)
    claimed = payload.get('const_ref') or payload.get('name')
    if base['status'] != 'agrees' or payload.get('definition') or not claimed:
        return {'name': 'wrong_value', 'detected': False,
                'status': 'no_fixture', 'observed': base['status']}

    def patch(payload):
        if payload.get('const_ref') is not None:
            payload['const_ref'] = str(payload['const_ref']) + '_X'
        else:
            payload['name'] = str(payload['name']) + '_X'

    row = check('script/x.lua', _mutate(record, patch), index, sources,
                funcs_cache)
    return {'name': 'wrong_value', 'before': claimed,
            'after': str(claimed) + '_X', 'expected': 'role_argument_differs',
            'detected': row['status'] == 'role_argument_differs',
            'observed': row['status']}


def run_negatives(path, records, index, sources, funcs_cache, check):
    from . import records_role
    cases = {}
    role = [r for r in records
            if r.get('obligation') in records_role.ROLE_METHODS
            and check(path, r, index, sources, funcs_cache)['status'] == 'agrees']
    factories = (('invent_role_function', negative_invent_role_function),
                 ('wrong_params', negative_wrong_params),
                 ('wrong_script_sha', negative_wrong_script_sha),
                 ('wrong_value', negative_wrong_value))
    for name, factory in factories:
        case = None
        for record in role:
            case = factory(record, index, sources, funcs_cache, check)
            if case.get('status') != 'no_fixture':
                break
        if case is None:
            case = {'name': name, 'detected': False, 'status': 'no_fixture',
                    'reason': 'no_role_record'}
        cases[f'{name}@{path}'] = case
    return cases
