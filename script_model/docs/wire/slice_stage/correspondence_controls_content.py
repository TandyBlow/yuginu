# -*- coding: utf-8 -*-
"""correspondence_controls_content — K1 漏译 / K2 错参 / K3 错目标。"""
import copy

from .correspondence_control_util import (dep_args, dep_record, has_lit_arg,
                                          no_fixture, pick, rerun_calls, result)


def drop_record(model):
    control = {'id': 'K1', 'class': '漏译',
               'mutation': '删除 O-REPR-STRUCT 记录',
               'expected': ['C6_record_absent']}
    path, call = pick(model, lambda p, c: any(
        rec.get('obligation') == 'O-REPR-STRUCT'
        and (rec.get('evidence') or {}).get('source_ptr') == c['ptr']
        for rec in model['records'][p]))
    if call is None:
        return no_fixture(control)
    records = [rec for rec in model['records'][path]
               if not (rec.get('obligation') == 'O-REPR-STRUCT'
                       and (rec.get('evidence') or {}).get('source_ptr') == call['ptr'])]
    results, _ = rerun_calls(model, path, model['ledger'][path], records)
    exits = [exit for item in results if item['ptr'] == call['ptr']
             for exit in item['exits']]
    return result(dict(control, path=path, ptr=call['ptr']), exits,
                  'record removed from in-memory copy')


def wrong_arg(model):
    control = {'id': 'K2', 'class': '错参',
               'mutation': '把 O-DEP 实参字面量改错',
               'expected': ['C8_arg_literal_mismatch']}
    path, call = pick(model, lambda p, c: has_lit_arg(model['records'][p], c['ptr']))
    if call is None:
        return no_fixture(control)
    records = copy.deepcopy(model['records'][path])
    mutated = None
    for arg in dep_args(dep_record(records, call['ptr'])):
        if arg.get('value_kind') != 'lit':
            continue
        value = arg['literal']
        arg['literal'] = (not value if isinstance(value, bool)
                          else value + 'X' if isinstance(value, str)
                          else value + 1)
        mutated = (value, arg['literal'])
        break
    results, _ = rerun_calls(model, path, model['ledger'][path], records)
    exits = [exit for item in results if item['ptr'] == call['ptr']
             for exit in item['exits']]
    return result(dict(control, path=path, ptr=call['ptr']), exits,
                  f'literal {mutated[0]!r} -> {mutated[1]!r}')


def wrong_target(model):
    control = {'id': 'K3', 'class': '错目标',
               'mutation': '把 O-DEP 目标换成另一个合同终点',
               'expected': ['C8_endpoint_mismatch']}
    path, call = pick(model, lambda p, c: dep_record(model['records'][p], c['ptr'])
                      is not None)
    if call is None:
        return no_fixture(control)
    records = copy.deepcopy(model['records'][path])
    target = dep_record(records, call['ptr'])['representations'][0]['payload']['target']
    current = target['primitive_id']
    others = sorted(value for value in model['endpoints'].values()
                    if value != current)
    if not others:
        return no_fixture(control)
    target['primitive_id'] = others[0]
    results, _ = rerun_calls(model, path, model['ledger'][path], records)
    exits = [exit for item in results if item['ptr'] == call['ptr']
             for exit in item['exits']]
    return result(dict(control, path=path, ptr=call['ptr']), exits,
                  f'{current} -> {target["primitive_id"]}')
