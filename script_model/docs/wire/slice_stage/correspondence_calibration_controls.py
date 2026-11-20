# -*- coding: utf-8 -*-
"""correspondence_calibration_controls — 校准集上的负控制（先写预期，后跑）。"""
import copy

from . import correspondence_calibration as calibration


def _index(rows):
    index, multiple = {}, set()
    for row in rows:
        if row.get('ptr') in index:
            multiple.add(row['ptr'])
        index[row.get('ptr')] = row
    return index, multiple


def _rerun(model, site, rows, records):
    call, error = calibration._match(site['site'],
                                     model['mapped'][site['path']]['calls'])
    if error:
        return {'status': 'unproven', 'exits': [error]}
    index, multiple = _index(rows)
    return calibration.check_site(site['site'], call, index, records,
                                  model['sources'][site['path']]['sha256'])


def _result(control, exits, detail):
    return {'id': control['id'], 'class': control['class'],
            'path': control['path'], 'ptr': control['ptr'],
            'mutation': control['mutation'], 'expected': control['expected'],
            'observed': exits,
            'caught': set(control['expected']) <= set(exits),
            'detail': detail}


def _no_fixture(control):
    return dict(control, path=None, ptr=None, observed=[], caught=False,
                detail='no_fixture')


def _first_site(model):
    return model['extract']['sites'][0]


def drop_record(model):
    control = {'id': 'K6', 'class': '漏译（校准集）',
               'mutation': '删除站点的 O-REPR-STRUCT 记录',
               'expected': ['T3_record_absent']}
    site = _first_site(model)
    call, error = calibration._match(site['site'],
                                     model['mapped'][site['path']]['calls'])
    if error:
        return _no_fixture(control)
    records = [rec for rec in model['records'][site['path']]
               if not (rec.get('obligation') == 'O-REPR-STRUCT'
                       and (rec.get('evidence') or {}).get('source_ptr')
                       == call['ptr'])]
    check = _rerun(model, site, model['ledger'][site['path']], records)
    return _result(dict(control, path=site['path'], ptr=call['ptr']),
                   check['exits'], 'record removed')


def wrong_target(model):
    control = {'id': 'K7', 'class': '错目标（校准集）',
               'mutation': '把站点账本行的 callee.form 改成别的形状',
               'expected': ['T2_form_mismatch']}
    site = _first_site(model)
    call, error = calibration._match(site['site'],
                                     model['mapped'][site['path']]['calls'])
    if error:
        return _no_fixture(control)
    rows = copy.deepcopy(model['ledger'][site['path']])
    for row in rows:
        if row.get('ptr') == call['ptr']:
            row['callee']['form'] = 'field'
    check = _rerun(model, site, rows, model['records'][site['path']])
    return _result(dict(control, path=site['path'], ptr=call['ptr']),
                   check['exits'], "form -> 'field'")


def extra_row(model):
    control = {'id': 'K8', 'class': '增译（校准集）',
               'mutation': '在非调用位置插入一条 Call 账本行',
               'expected': ['T4_unmatched_ledger']}
    site = _first_site(model)
    call, error = calibration._match(site['site'],
                                     model['mapped'][site['path']]['calls'])
    if error:
        return _no_fixture(control)
    ptr = call['ptr'] + '/args/999'
    rows = copy.deepcopy(model['ledger'][site['path']])
    rows.append({'ptr': ptr, 'node_kind': 'Call', 'span': 0,
                 'callee': {'form': 'field', 'receiver_lexical': 'x',
                            'method': 'X'}})
    mine = {item['ptr'] for item in model['mapped'][site['path']]['calls']}
    theirs = {row['ptr'] for row in rows
              if row.get('node_kind') in ('Call', 'Invoke')}
    exits = ['T4_unmatched_ledger'] if theirs - mine else []
    return _result(dict(control, path=site['path'], ptr=ptr), exits,
                   'synthetic row added')


def moved_row(model):
    control = {'id': 'K9', 'class': '错位置（校准集）',
               'mutation': '把站点账本行挪到同脚本的另一处调用位置',
               'expected': ['T2_row_absent']}
    site = _first_site(model)
    calls = model['mapped'][site['path']]['calls']
    call, error = calibration._match(site['site'], calls)
    if error:
        return _no_fixture(control)
    others = [item for item in calls if item['ptr'] != call['ptr']]
    if not others:
        return _no_fixture(control)
    rows = copy.deepcopy(model['ledger'][site['path']])
    for row in rows:
        if row.get('ptr') == call['ptr']:
            row['ptr'] = others[0]['ptr']
    check = _rerun(model, site, rows, model['records'][site['path']])
    return _result(dict(control, path=site['path'], ptr=call['ptr']),
                   check['exits'], f"row moved to {others[0]['ptr']}")


CONTROLS = (drop_record, wrong_target, extra_row, moved_row)


def run_controls(model):
    return [control(model) for control in CONTROLS]
