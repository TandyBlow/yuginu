# -*- coding: utf-8 -*-
"""O-REG / O-TRIGGER / O-ACTION 记录内容对账的负控制。

三条控制，均从本来一致的记录出发注入错误：

1. `drop_assembly_entry`：删掉注册记录装配清单里的一项 → 期望
   `assembly_record_missing`；
2. `swap_trigger_code`：把触发记录声称的效果码换掉 → 期望 `code_differs`；
3. `wrong_action_arg`：把动作记录声称的实参改掉 → 期望 `args_differ`。

没有可注入素材时如实返回 `no_fixture`。
"""
import copy


def _mutate(record, patch):
    cloned = copy.deepcopy(record)
    patch(cloned['representations'][0]['payload'])
    return cloned


def negative_inject_assembly(record, index, records_by_id, check):
    """在装配清单里塞一个不存在的记录 id → 必须报 `assembly_record_missing`。"""
    base = check('script/x.lua', record, index, records_by_id)
    assembly = (record['representations'][0]['payload'] or {}).get('assembly') or []
    if base['status'] != 'agrees' or not assembly:
        return {'name': 'inject_assembly_entry', 'detected': False,
                'status': 'no_fixture', 'observed': base['status']}
    bogus = 'script/x.lua#/functions/s.invented/body/body/0/expr#O-DECL-ATTR'
    row = check('script/x.lua',
                _mutate(record, lambda p: p['assembly'].append(bogus)), index,
                records_by_id)
    return {'name': 'inject_assembly_entry', 'injected': bogus,
            'expected': 'assembly_record_missing',
            'detected': row['status'] == 'assembly_record_missing',
            'observed': row['status']}


def negative_swap_code(record, index, check):
    base = check('script/x.lua', record, index)
    payload = record['representations'][0]['payload'] or {}
    code = payload.get('code')
    if base['status'] not in ('agrees', 'effect_type_unchecked') or not code:
        return {'name': 'swap_code', 'detected': False,
                'status': 'no_fixture', 'observed': base['status']}

    def patch(payload):
        payload['code'] = 'EFFECT_INVENTED_CODE'

    row = check('script/x.lua', _mutate(record, patch), index)
    return {'name': 'swap_code', 'before': code,
            'after': 'EFFECT_INVENTED_CODE', 'expected': 'code_differs',
            'detected': row['status'] == 'code_differs',
            'observed': row['status']}


def negative_wrong_action_arg(record, index, names, check):
    base = check('script/x.lua', record, index, names)
    payload = record['representations'][0]['payload'] or {}
    args = [arg for arg in payload.get('args') or []
            if arg.get('literal') is not None]
    if base['status'] != 'agrees' or not args:
        return {'name': 'wrong_action_arg', 'detected': False,
                'status': 'no_fixture', 'observed': base['status']}
    target = args[-1]

    def patch(payload):
        for arg in payload.get('args') or []:
            if arg.get('slot') == target.get('slot'):
                arg['literal'] = str(arg['literal']) + '9'

    row = check('script/x.lua', _mutate(record, patch), index, names)
    return {'name': 'wrong_action_arg', 'before': target.get('literal'),
            'after': str(target.get('literal')) + '9',
            'expected': 'args_differ',
            'detected': row['status'] == 'args_differ',
            'observed': row['status']}


def run_negatives(path, records, index, records_by_id, names):
    from . import records_reg
    cases = {}
    reg = [r for r in records if r['obligation'] == 'O-REG']
    trig = [r for r in records if r['obligation'] == 'O-TRIGGER']
    act = [r for r in records if r['obligation'] == 'O-ACTION']

    def reg_check(p, rec, idx, by_id):
        return records_reg.check_registration(p, rec, idx, by_id)

    def trig_check(p, rec, idx):
        return records_reg.check_trigger(p, rec, idx)

    def act_check(p, rec, idx, name_map):
        return records_reg.check_action(p, rec, idx, name_map)

    case = None
    for record in reg:
        case = negative_inject_assembly(record, index, records_by_id, reg_check)
        if case.get('status') != 'no_fixture':
            break
    cases[f'inject_assembly_entry@{path}'] = case or {
        'name': 'inject_assembly_entry', 'detected': False,
        'status': 'no_fixture', 'reason': 'no_registration_record'}

    case = None
    for record in trig:
        case = negative_swap_code(record, index, trig_check)
        if case.get('status') != 'no_fixture':
            break
    cases[f'swap_code@{path}'] = case or {
        'name': 'swap_code', 'detected': False, 'status': 'no_fixture',
        'reason': 'no_trigger_record'}

    case = None
    for record in act:
        case = negative_wrong_action_arg(record, index, names, act_check)
        if case.get('status') != 'no_fixture':
            break
    cases[f'wrong_action_arg@{path}'] = case or {
        'name': 'wrong_action_arg', 'detected': False, 'status': 'no_fixture',
        'reason': 'no_action_record'}
    return cases
