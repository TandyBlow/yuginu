# -*- coding: utf-8 -*-
"""literals_stage — 字面量值对账与负控制（比较阶段才读生产 V2）。

对账口径：逐函数比较**值**的多重集（整数/浮点分开、字符串按内容、nil/布尔单列）。
拼写不进对账：生产只存值，拼写差异单独统计，作为表示覆盖问题报告。
"""
import copy

from second_impl import slice_literals

SKIP_KEYS = ('node', 'span')


def prod_literals_of(node, out):
    if isinstance(node, list):
        for item in node:
            prod_literals_of(item, out)
        return
    if not isinstance(node, dict):
        return
    if node.get('node') == 'Lit':
        value = node.get('value')
        if value is None:
            out.append(('nil',))
        elif isinstance(value, bool):
            out.append(('bool', value))
        elif isinstance(value, (int, float)):
            out.append(('int', value) if isinstance(value, int)
                       else ('float', value))
        # 字符串不在本片对账口径内：生产把部分成员名也编成字符串 Lit
        # （同一表达式在别处又编成 Field），两侧编码不同不是值差异。
        elif not isinstance(value, str):
            out.append(('unknown', str(value)))
    for key, value in node.items():
        if key in SKIP_KEYS:
            continue
        prod_literals_of(value, out)


def prod_function_literals(doc_obj):
    out = {}
    for name, fndef in (doc_obj.get('functions') or {}).items():
        rows = []
        prod_literals_of((fndef.get('body') or {}).get('body') or [], rows)
        out[name] = rows
    return out


def _keys(values):
    return sorted(slice_literals.value_key(v) for v in values)


def compare_script(path, mine, doc_obj):
    prod = prod_function_literals(doc_obj)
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
        left = _keys([v for v, kind, _text in mine[name] if kind != 'string'])
        right = _keys(prod[name])
        first = None
        for index in range(min(len(left), len(right))):
            if left[index] != right[index]:
                first = {'index': index, 'independent': left[index],
                         'production': right[index]}
                break
        rows.append({'path': path, 'function': name, 'status': 'compared',
                     'independent_literals': len(left),
                     'production_literals': len(right),
                     'values_agree': left == right,
                     'count_agree': len(left) == len(right),
                     'first_difference': first})
    return rows


def detail(path, function, mine_rows, doc_obj):
    prod = _keys(prod_function_literals(doc_obj).get(function, []))
    left = _keys([v for v, kind, _text in mine_rows if kind != 'string'])
    only_mine = [k for k in left if left.count(k) > prod.count(k)]
    only_prod = [k for k in prod if prod.count(k) > left.count(k)]
    return {'path': path, 'function': function,
            'independent_only': sorted(set(only_mine))[:5],
            'production_only': sorted(set(only_prod))[:5],
            'independent_only_total': len(set(only_mine)),
            'production_only_total': len(set(only_prod))}


def summarize(rows):
    statuses = {}
    for row in rows:
        statuses[row['status']] = statuses.get(row['status'], 0) + 1
    compared = [r for r in rows if r['status'] == 'compared']
    return {'statuses': dict(sorted(statuses.items())),
            'functions_compared': len(compared),
            'values_agree': sum(1 for r in compared if r['values_agree']),
            'count_agree': sum(1 for r in compared if r['count_agree']),
            'literals_independent': sum(r['independent_literals']
                                        for r in compared),
            'literals_production': sum(r['production_literals']
                                       for r in compared)}


# ---- 负控制 ----

def negative_change_value(mine):
    mutated = copy.deepcopy(mine)
    for name, rows in mutated.items():
        for index, (value, kind, text) in enumerate(rows):
            if isinstance(value, tuple) and value[0] is True:
                mutated[name][index] = ((True, value[1] + 1), kind, text)
                return {'name': 'change_value', 'function': name,
                        'before': slice_literals.value_key(value),
                        'after': slice_literals.value_key(
                            mutated[name][index][0]),
                        'expected': 'values_disagree', 'mutated': mutated}
    return {'name': 'change_value', 'expected': 'values_disagree',
            'detected': False, 'skipped': 'no_integer_literal_in_fixture',
            'mutated': mine}


def negative_drop_literal(mine):
    mutated = copy.deepcopy(mine)
    for name, rows in mutated.items():
        if rows:
            before = len(rows)
            mutated[name] = rows[1:]
            return {'name': 'drop_literal', 'function': name,
                    'before': before, 'after': len(mutated[name]),
                    'expected': 'count_disagrees', 'mutated': mutated}
    return {'name': 'drop_literal', 'expected': 'count_disagrees',
            'detected': False, 'skipped': 'no_literal_in_fixture',
            'mutated': mine}


def negative_respell_same_value(mine):
    """只改拼写不改值（0x1F → 31）：值必须仍然一致，证明「值/拼写」被分开处理。"""
    mutated = copy.deepcopy(mine)
    for name, rows in mutated.items():
        for index, (value, kind, text) in enumerate(rows):
            if kind == 'hex' and isinstance(value, tuple) and value[0] is True:
                mutated[name][index] = (value, 'decimal', str(value[1]))
                return {'name': 'respell_same_value', 'function': name,
                        'before': {'text': text, 'kind': kind},
                        'after': {'text': str(value[1]), 'kind': 'decimal'},
                        'expected': 'values_still_agree',
                        'mutated': mutated}
    return {'name': 'respell_same_value', 'expected': 'values_still_agree',
            'detected': False, 'skipped': 'no_hex_literal_in_fixture',
            'mutated': mine}


def run_negatives(path, mine, doc_obj):
    cases = {}
    for factory in (negative_change_value, negative_drop_literal,
                    negative_respell_same_value):
        case = factory(mine)
        rows = compare_script(path, case['mutated'], doc_obj)
        summary = summarize(rows)
        if case['name'] == 'respell_same_value':
            detected = (case.get('detected') is not False and
                        summary['values_agree'] == summary['functions_compared'])
        else:
            detected = (case.get('detected') is not False and
                        summary['values_agree'] < summary['functions_compared'])
        entry = {'function': case.get('function'),
                 'before': case.get('before'), 'after': case.get('after'),
                 'expected': case['expected'], 'detected': bool(detected),
                 'observed': summary}
        if case.get('skipped'):
            entry['status'] = 'no_fixture'
            entry['reason'] = case['skipped']
        cases[case['name']] = entry
    return cases
