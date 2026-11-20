# -*- coding: utf-8 -*-
"""shapes_stage — 语句形状切片的中性对账与负控制（比较阶段才读生产 V2）。

对账口径：逐函数比较语句形状序列（种类 + 结构计数），不做常量拼写比较。
状态：
- `compared`：两侧都有该函数，给出了形状序列对比结果；
- `function_missing_in_independent` / `function_missing_in_production`：函数集合差异。
每条结果另带 `shape_agree`（序列逐位相同）与 `first_difference`（首个不同位置）。
"""
import copy

STEP_MAP = {'CallStep': 'CallStep', 'LocalAssign': 'LocalAssign',
            'Assign': 'Assign', 'IfStep': 'IfStep',
            'WhileStep': 'WhileStep', 'RepeatStep': 'RepeatStep',
            'ForNumStep': 'ForNumStep', 'ForInStep': 'ForInStep',
            'DoStep': 'DoStep', 'ReturnStep': 'ReturnStep',
            'BreakStep': 'BreakStep', 'GotoStep': 'GotoStep',
            'LabelStep': 'LabelStep', 'FunctionDef': 'FunctionDef'}


def _call_form(expr):
    node = (expr or {}).get('node')
    if node == 'Invoke':
        return 'invoke'
    if node == 'Call':
        return 'call'
    if node == 'Paren':
        return 'paren'
    return str(node)


def prod_shape(stmt):
    node = stmt.get('node')
    if node == 'LocalAssign':
        return ('LocalAssign', len(stmt.get('targets') or []),
                len(stmt.get('values') or []))
    if node == 'Assign':
        return ('Assign', len(stmt.get('targets') or []),
                len(stmt.get('values') or []))
    if node == 'CallStep':
        return ('CallStep', _call_form(stmt.get('expr')))
    if node == 'ReturnStep':
        return ('ReturnStep', len(stmt.get('values') or []))
    if node == 'IfStep':
        return ('IfStep', len(stmt.get('branches') or []),
                bool(stmt.get('orelse')))
    if node == 'ForInStep':
        return ('ForInStep', len(stmt.get('targets') or
                                  stmt.get('names') or []))
    if node in STEP_MAP:
        return (STEP_MAP[node],)
    return ('unsupported', str(node))


def prod_shapes(doc_obj):
    out = {}
    for name, fndef in (doc_obj.get('functions') or {}).items():
        body = (fndef.get('body') or {}).get('body') or []
        out[name] = [prod_shape(stmt) for stmt in body]
    return out


def _as_list(shapes):
    return [list(s) for s in shapes]


def prod_top_shapes(doc_obj):
    body = (doc_obj.get('top_body') or {}).get('body') or []
    return [prod_shape(stmt) for stmt in body]


def compare_top(path, mine_top, doc_obj):
    """顶层语句形状对账（不经过函数索引）。"""
    left = _as_list(mine_top)
    right = _as_list(prod_top_shapes(doc_obj))
    first = None
    for index in range(min(len(left), len(right))):
        if left[index] != right[index]:
            first = {'index': index, 'independent': left[index],
                     'production': right[index]}
            break
    return {'path': path, 'scope': 'top_body', 'status': 'compared',
            'independent_statements': len(left),
            'production_statements': len(right),
            'shape_agree': left == right, 'length_agree': len(left) == len(right),
            'first_difference': first}


def compare_script(path, mine, doc_obj):
    prod = prod_shapes(doc_obj)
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
        left, right = _as_list(mine[name]), _as_list(prod[name])
        first = None
        for index in range(min(len(left), len(right))):
            if left[index] != right[index]:
                first = {'index': index, 'independent': left[index],
                         'production': right[index]}
                break
        row = {'path': path, 'function': name, 'status': 'compared',
               'independent_statements': len(left),
               'production_statements': len(right),
               'shape_agree': left == right,
               'first_difference': first,
               'length_agree': len(left) == len(right)}
        rows.append(row)
    return rows


def summarize(rows):
    statuses = {}
    for row in rows:
        statuses[row['status']] = statuses.get(row['status'], 0) + 1
    compared = [r for r in rows if r['status'] == 'compared']
    return {
        'statuses': dict(sorted(statuses.items())),
        'functions_compared': len(compared),
        'shape_agree': sum(1 for r in compared if r['shape_agree']),
        'length_agree': sum(1 for r in compared if r['length_agree']),
        'kind_only_differences': sum(
            1 for r in compared if not r['shape_agree'] and r['length_agree']),
    }


def classify(rows):
    """把形状差异按「首个不同位置」的两侧种类归类，便于归因。"""
    buckets = {}
    for row in rows:
        if row['status'] != 'compared' or row['shape_agree']:
            continue
        first = row['first_difference'] or {}
        key = (str((first.get('independent') or ['-'])[0]),
               str((first.get('production') or ['-'])[0]))
        buckets[key] = buckets.get(key, 0) + 1
    return {f'{k[0]}->{k[1]}': v for k, v in sorted(buckets.items(),
                                                    key=lambda kv: -kv[1])}


# ---- 负控制：在独立侧制造已知错误，看本阶段是否检出 ----

def negative_drop_statement(mine):
    """删掉一条语句 → 长度变化应被检出。"""
    mutated = copy.deepcopy(mine)
    name = next(n for n, shapes in mutated.items() if len(shapes) >= 2)
    before = _as_list(mutated[name])
    mutated[name] = mutated[name][1:]
    return {'name': 'drop_statement', 'function': name, 'before': before,
            'after': _as_list(mutated[name]),
            'expected': 'length_or_shape_disagrees', 'mutated': mutated}


def negative_swap_branch_count(mine):
    """改一个 if 的分支计数 → 形状应被检出。"""
    mutated = copy.deepcopy(mine)
    target = None
    for name, shapes in mutated.items():
        for index, shape in enumerate(shapes):
            if shape[0] == 'IfStep':
                target = (name, index)
                break
        if target:
            break
    if target is None:
        return {'name': 'swap_branch_count', 'expected': 'shape_disagrees',
                'detected': False, 'reason': 'no_if_statement_in_fixture'}
    name, index = target
    before = list(mutated[name][index])
    mutated[name][index] = ('IfStep',
                            before[1] + 1 if len(before) > 1 else 1,
                            not (before[2] if len(before) > 2 else False))
    return {'name': 'swap_branch_count', 'function': name, 'index': index,
            'before': before, 'after': list(mutated[name][index]),
            'expected': 'shape_disagrees', 'mutated': mutated}


def negative_invent_function(mine):
    """凭空加一个函数 → 函数集合差异应被检出。"""
    mutated = copy.deepcopy(mine)
    name = 'invented.function'
    mutated[name] = [('CallStep', 'call')]
    return {'name': 'invent_function', 'function': name,
            'expected': 'function_missing_in_production', 'mutated': mutated}


def run_negatives(path, mine, doc_obj):
    cases = {}
    for factory in (negative_drop_statement, negative_swap_branch_count,
                    negative_invent_function):
        case = factory(mine)
        rows = compare_script(path, case['mutated'], doc_obj)
        summary = summarize(rows)
        detected = summary['shape_agree'] < summary['functions_compared'] or \
            summary['statuses'].get('function_missing_in_production', 0) > 0
        cases[case['name']] = {'function': case.get('function'),
                               'index': case.get('index'),
                               'before': case.get('before'),
                               'after': case.get('after'),
                               'expected': case['expected'],
                               'detected': bool(detected),
                               'observed': summary}
    return cases
