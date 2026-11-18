# -*- coding: utf-8 -*-
"""correspondence_controls_position — K4 增译 / K5 错位置。"""
import copy

from . import correspondence_reverse
from .correspondence_control_util import (clean, no_fixture, pick,
                                          rerun_calls, result)


def extra_row(model):
    control = {'id': 'K4', 'class': '增译',
               'mutation': '在无调用的语句位置插入一条 Invoke 账本行',
               'expected': ['C9_row_without_source']}
    path, anchor = None, None
    for candidate in sorted(model['paths']):
        anchors = model['slices'][candidate]['anchors']
        if anchors:
            path, anchor = candidate, anchors[0]
            break
    if anchor is None:
        return no_fixture(control)
    rows = copy.deepcopy(model['ledger'][path])
    ptr = anchor['ptr'] + '/expr'
    rows.append({'path': path, 'ptr': ptr, 'node_kind': 'Invoke', 'span': 0,
                 'callee': {'form': 'field', 'receiver_lexical': 'x',
                            'method': 'X'},
                 'obligations': ['O-REPR-STRUCT'], 'translation': []})
    rerun_calls(model, path, rows, model['records'][path])
    reverse = correspondence_reverse.check_reverse(
        model['slices'][path], rows,
        {call['ptr'] for call in model['slices'][path]['calls']})
    exits = [exit for item in reverse['unattributed'] for exit in item['exits']]
    return result(dict(control, path=path, ptr=ptr), exits, 'synthetic row added')


def duplicate_row(model):
    control = {'id': 'P2', 'class': '重复行',
               'mutation': '复制一条真实账本行（同一指针两行）',
               'expected': ['C4_row_multiple']}
    path, call = pick(model, lambda p, c: True)
    if call is None:
        return no_fixture(control)
    rows = copy.deepcopy(model['ledger'][path])
    row = next(row for row in rows if row.get('ptr') == call['ptr'])
    rows.append(copy.deepcopy(row))
    results, _ = rerun_calls(model, path, rows, model['records'][path])
    exits = [exit for item in results if item['ptr'] == call['ptr']
             for exit in item['exits']]
    return result(dict(control, path=path, ptr=call['ptr']), exits,
                  'row duplicated at the same ptr')


def row_sha(model):
    control = {'id': 'P13', 'class': '版本闸',
               'mutation': '把一条账本行的 source_sha256 改成零串',
               'expected': ['C1_row_sha_mismatch']}
    path, call = pick(model, lambda p, c: True)
    if call is None:
        return no_fixture(control)
    rows = copy.deepcopy(model['ledger'][path])
    row = next(row for row in rows if row.get('ptr') == call['ptr'])
    row['source_sha256'] = '0' * 64
    results, _ = rerun_calls(model, path, rows, model['records'][path])
    exits = [exit for item in results if item['ptr'] == call['ptr']
             for exit in item['exits']]
    return result(dict(control, path=path, ptr=call['ptr']), exits,
                  'row source_sha256 -> zeros')


def enumeration_anchor(model):
    control = {'id': 'K10', 'class': '调用-only 锚点缺失',
               'mutation': '删除全调用函数中一条 Invoke 账本行',
               'expected': ['C3_enumeration_mismatch', 'C4_row_absent']}
    path, call = None, None
    for candidate in sorted(model['paths']):
        for item in sorted(model['slices'][candidate]['calls'],
                           key=lambda entry: (entry['function'],
                                              entry['index'])):
            base = next((result for result in model['baseline'][candidate]
                         if result['ptr'] == item['ptr']), None)
            if base and base.get('index_anchor') == 'enumeration' \
                    and clean(model, candidate, item):
                path, call = candidate, item
                break
        if call:
            break
    if call is None:
        return no_fixture(control)
    rows = [row for row in copy.deepcopy(model['ledger'][path])
            if row.get('ptr') != call['ptr']]
    results, _ = rerun_calls(model, path, rows, model['records'][path])
    exits = [exit for item in results if item['ptr'] == call['ptr']
             for exit in item['exits']]
    return result(dict(control, path=path, ptr=call['ptr']), exits,
                  'call row removed from enumeration-anchored function')


def moved_row(model):
    control = {'id': 'K5', 'class': '错位置（同一次出现的直接检验）',
               'mutation': '把一条真实账本行挪到相邻的非调用语句位置',
               'expected': ['C4_row_absent', 'C9_row_without_source']}
    path, call, target_index = None, None, None
    for candidate in sorted(model['paths']):
        blocks = {block['name']: block for block in
                  model['slices'][candidate]['blocks']}
        for item in sorted(model['slices'][candidate]['calls'],
                           key=lambda entry: (entry['function'], entry['index'])):
            body = blocks[item['function']]['body']
            if item['index'] + 1 < len(body) \
                    and body[item['index'] + 1].get('kind') != 'call_stmt' \
                    and clean(model, candidate, item):
                path, call, target_index = candidate, item, item['index'] + 1
                break
        if call:
            break
    if call is None:
        return no_fixture(control)
    rows = copy.deepcopy(model['ledger'][path])
    for row in rows:
        if row.get('ptr') == call['ptr']:
            row['ptr'] = (f"/functions/{call['function']}/body/body/"
                          f"{target_index}/expr")
    results, _ = rerun_calls(model, path, rows, model['records'][path])
    reverse = correspondence_reverse.check_reverse(
        model['slices'][path], rows,
        {entry['ptr'] for entry in model['slices'][path]['calls']})
    exits = [exit for item in results if item['ptr'] == call['ptr']
             for exit in item['exits']]
    exits += [exit for item in reverse['unattributed'] for exit in item['exits']]
    return result(dict(control, path=path, ptr=call['ptr']), exits,
                  f'row moved to index {target_index}')
