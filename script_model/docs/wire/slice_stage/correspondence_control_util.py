# -*- coding: utf-8 -*-
"""correspondence_control_util — 负控制的共用选择与重跑工具（不改判据）。"""
from . import correspondence_checks


def calls(model):
    rows = []
    for path in sorted(model['paths']):
        for call in sorted(model['slices'][path]['calls'],
                           key=lambda item: (item['function'], item['index'])):
            rows.append((path, call))
    return rows


def baseline(model, path, call):
    for result in model['baseline'][path]:
        if result['ptr'] == call['ptr']:
            return result
    return None


def clean(model, path, call):
    result = baseline(model, path, call)
    return result is not None and not result['exits'] \
        and result['correspondence'] == 'proven' \
        and result['content'] in ('proven', 'unjudged')


def pick(model, predicate):
    for path, call in calls(model):
        if clean(model, path, call) and predicate(path, call):
            return path, call
    return None, None


def dep_record(records, ptr):
    found = [rec for rec in records if rec.get('obligation') == 'O-DEP'
             and (rec.get('evidence') or {}).get('source_ptr') == ptr]
    return found[0] if len(found) == 1 else None


def dep_args(record):
    reps = record.get('representations') or []
    return ((reps[0] if reps else {}).get('payload') or {}).get('args') or []


def has_lit_arg(records, ptr):
    record = dep_record(records, ptr)
    return record is not None and any(
        arg.get('value_kind') == 'lit' for arg in dep_args(record))


def rerun_calls(model, path, rows, records):
    return correspondence_checks.check_calls(
        model['slices'][path], rows, records, model['endpoints'],
        model['sources'][path]['sha256'])


def result(control, exits, detail):
    return {'id': control['id'], 'class': control['class'],
            'path': control['path'], 'ptr': control['ptr'],
            'mutation': control['mutation'], 'expected': control['expected'],
            'observed': exits,
            'caught': set(control['expected']) <= set(exits),
            'detail': detail}


def no_fixture(control):
    return dict(control, path=None, ptr=None, observed=[], caught=False,
                detail='no_fixture')
