# -*- coding: utf-8 -*-
"""correspondence_controls_content — K1 漏译 / K2 错参 / K3 错目标。"""
import copy

from . import correspondence_reverse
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


def _row(model, path, call):
    return next((row for row in model['ledger'][path]
                 if row.get('ptr') == call['ptr']), None)


def _struct(records, row):
    ids = [item.get('id') for item in (row or {}).get('translation') or []
           if item.get('obligation') == 'O-REPR-STRUCT']
    if len(ids) != 1:
        return None
    found = [rec for rec in records if rec.get('id') == ids[0]]
    return found[0] if len(found) == 1 else None


def record_ptr(model):
    control = {'id': 'P8', 'class': '记录指针错配',
               'mutation': '改 O-REPR-STRUCT 记录的 evidence.source_ptr',
               'expected': ['C6_record_ptr_mismatch']}
    path, call = pick(model, lambda p, c: _struct(
        model['records'][p], _row(model, p, c)) is not None)
    if call is None:
        return no_fixture(control)
    records = copy.deepcopy(model['records'][path])
    record = _struct(records, _row(model, path, call))
    record['evidence']['source_ptr'] = call['ptr'] + '/FORGED'
    results, _ = rerun_calls(model, path, model['ledger'][path], records)
    exits = [exit for item in results if item['ptr'] == call['ptr']
             for exit in item['exits']]
    return result(dict(control, path=path, ptr=call['ptr']), exits,
                  'record source_ptr shifted by one suffix')


def record_sha(model):
    control = {'id': 'P9', 'class': '记录版本错配',
               'mutation': '改 O-REPR-STRUCT 记录的 identity.script_sha256',
               'expected': ['C6_record_sha_mismatch']}
    path, call = pick(model, lambda p, c: _struct(
        model['records'][p], _row(model, p, c)) is not None)
    if call is None:
        return no_fixture(control)
    records = copy.deepcopy(model['records'][path])
    record = _struct(records, _row(model, path, call))
    record['evidence']['source_sha256'] = '0' * 64
    results, _ = rerun_calls(model, path, model['ledger'][path], records)
    exits = [exit for item in results if item['ptr'] == call['ptr']
             for exit in item['exits']]
    return result(dict(control, path=path, ptr=call['ptr']), exits,
                  'record source_sha256 -> zeros')


def struct_payload(model):
    control = {'id': 'P10', 'class': '结构载荷错配',
               'mutation': '改 struct_slot 的 name 与 child_keys',
               'expected': ['C7_struct_name', 'C7_struct_child_keys']}
    path, call = pick(model, lambda p, c: _struct(
        model['records'][p], _row(model, p, c)) is not None)
    if call is None:
        return no_fixture(control)
    records = copy.deepcopy(model['records'][path])
    record = _struct(records, _row(model, path, call))
    payload = record['representations'][0]['payload']
    payload['name'] = 'FORGED'
    payload['child_keys'] = ['FORGED']
    results, _ = rerun_calls(model, path, model['ledger'][path], records)
    exits = [exit for item in results if item['ptr'] == call['ptr']
             for exit in item['exits']]
    return result(dict(control, path=path, ptr=call['ptr']), exits,
                  'struct name/child_keys forged')


def extra_record(model):
    control = {'id': 'P12', 'class': '多余记录',
               'mutation': '插入一条无对应账本实例的交付记录',
               'expected': ['C11_record_without_row']}
    path = sorted(model['paths'])[0] if model.get('paths') else None
    if path is None:
        return no_fixture(control)
    records = copy.deepcopy(model['records'][path])
    fake_id = f'{path}#/FORGED#O-REPR-STRUCT'
    records.append({'id': fake_id, 'obligation': 'O-REPR-STRUCT',
                    'claim': 'translated', 'basis_id': None,
                    'representations': [],
                    'evidence': {'source_ptr': '/FORGED',
                                 'source_sha256': '0' * 64,
                                 'target_refs': []},
                    'deps': [], 'contract_versions': {}})
    rev = correspondence_reverse.check_records(model['ledger'][path], records)
    exits = [exit for item in rev['unmatched'] for exit in item['exits']]
    return result(dict(control, path=path, ptr='/FORGED'), exits,
                  'fake record added')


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
