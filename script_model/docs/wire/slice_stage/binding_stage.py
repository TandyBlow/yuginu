# -*- coding: utf-8 -*-
"""binding_stage — 形参与绑定的对账与负控制（比较阶段才读生产 V2）。

对账口径：
- **形参**：逐函数比较名字序列（顺序、个数、拼写）。这是两侧都有的事实。
- **变长标记**：生产 `functions[].params` 不含 `...`，源码侧单独统计。生产侧没有
  对应字段，因此只能单边统计并记为表示覆盖，不作对账。
- **局部别名**：生产侧没有对应结构，本片只在源码侧统计右值形态分布。
"""
import copy


def compare_script(path, mine, doc_obj):
    prod = {name: list(fndef.get('params') or [])
            for name, fndef in (doc_obj.get('functions') or {}).items()}
    rows = []
    for name in sorted(set(mine) | set(prod)):
        if name not in mine:
            rows.append({'path': path, 'function': name,
                         'status': 'function_missing_in_independent'})
            continue
        if name not in prod:
            rows.append({'path': path, 'function': name,
                         'status': 'function_missing_in_production'})
            continue
        left = list(mine[name]['params'])
        right = prod[name]
        first = None
        for index in range(min(len(left), len(right))):
            if left[index] != right[index]:
                first = {'index': index, 'independent': left[index],
                         'production': right[index]}
                break
        rows.append({'path': path, 'function': name, 'status': 'compared',
                     'params_agree': left == right,
                     'independent_params': len(left),
                     'production_params': len(right),
                     'vararg': bool(mine[name].get('vararg')),
                     'first_difference': first})
    return rows


def summarize(rows):
    statuses = {}
    for row in rows:
        statuses[row['status']] = statuses.get(row['status'], 0) + 1
    compared = [r for r in rows if r['status'] == 'compared']
    return {'statuses': dict(sorted(statuses.items())),
            'functions_compared': len(compared),
            'params_agree': sum(1 for r in compared if r['params_agree']),
            'params_independent': sum(r['independent_params'] for r in compared),
            'params_production': sum(r['production_params'] for r in compared),
            'vararg_functions': sum(1 for r in compared if r['vararg'])}


def classify(rows):
    buckets = {}
    for row in rows:
        if row['status'] != 'compared' or row['params_agree']:
            continue
        first = row['first_difference']
        key = 'length_differs' if first is None else 'param_name_differs'
        buckets[key] = buckets.get(key, 0) + 1
    return dict(sorted(buckets.items(), key=lambda kv: -kv[1]))


# ---- 负控制 ----

def negative_drop_param(mine):
    mutated = copy.deepcopy(mine)
    for name, entry in mutated.items():
        if entry['params']:
            before = list(entry['params'])
            entry['params'] = entry['params'][:-1]
            return {'name': 'drop_param', 'function': name, 'before': before,
                    'after': list(entry['params']),
                    'expected': 'params_disagree', 'mutated': mutated}
    return {'name': 'drop_param', 'expected': 'params_disagree',
            'detected': False, 'skipped': 'no_params_in_fixture',
            'mutated': mine}


def negative_rename_param(mine):
    mutated = copy.deepcopy(mine)
    for name, entry in mutated.items():
        if entry['params']:
            before = list(entry['params'])
            entry['params'][0] = 'invented_param'
            return {'name': 'rename_param', 'function': name,
                    'before': before, 'after': list(entry['params']),
                    'expected': 'params_disagree', 'mutated': mutated}
    return {'name': 'rename_param', 'expected': 'params_disagree',
            'detected': False, 'skipped': 'no_params_in_fixture',
            'mutated': mine}


def negative_invent_function(mine):
    mutated = copy.deepcopy(mine)
    mutated['invented.function'] = {'params': ['a'], 'vararg': False}
    return {'name': 'invent_function', 'function': 'invented.function',
            'expected': 'function_missing_in_production', 'mutated': mutated}


def run_negatives(path, mine, doc_obj):
    cases = {}
    for factory in (negative_drop_param, negative_rename_param,
                    negative_invent_function):
        case = factory(mine)
        rows = compare_script(path, case['mutated'], doc_obj)
        disagree = any(row['status'] == 'compared' and
                       not row['params_agree'] for row in rows)
        missing = any(row['status'] == 'function_missing_in_production'
                      for row in rows)
        entry = {'function': case.get('function'), 'before': case.get('before'),
                 'after': case.get('after'), 'expected': case['expected'],
                 'detected': bool(disagree or missing),
                 'observed': summarize(rows)}
        if case.get('skipped'):
            entry['status'] = 'no_fixture'
            entry['reason'] = case['skipped']
        cases[case['name']] = entry
    return cases
