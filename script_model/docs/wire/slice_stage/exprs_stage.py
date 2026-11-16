# -*- coding: utf-8 -*-
"""exprs_stage — 表达式内容切片的中性对账与负控制（比较阶段才读生产 V2）。

对账口径：逐函数比较调用签名**多重集摘要**（条数 + sha256）。摘要不一致时，对
该函数两侧重算签名多重集，给出「只在一侧出现的签名」样例，用于归因。

状态：
- `compared`：两侧都有该函数，摘要已比对；
- `function_missing_in_independent` / `function_missing_in_production`：函数集合差异。
"""
import copy

from second_impl import slice_exprs, slice_norm

SKIP_KEYS = ('node', 'span')


def prod_sigs_of(node, out):
    """遍历生产 V2 节点，收集 Call/Invoke 的归一签名。"""
    if isinstance(node, list):
        for item in node:
            prod_sigs_of(item, out)
        return
    if not isinstance(node, dict):
        return
    if node.get('node') in ('Call', 'Invoke'):
        out.append(slice_norm.prod_sig(node))
    for key, value in node.items():
        if key in SKIP_KEYS:
            continue
        prod_sigs_of(value, out)


def prod_function_sigs(doc_obj):
    out = {}
    for name, fndef in (doc_obj.get('functions') or {}).items():
        sigs = []
        prod_sigs_of((fndef.get('body') or {}).get('body') or [], sigs)
        out[name] = sigs
    return out


def compare_script(path, mine_digests, doc_obj):
    prod = prod_function_sigs(doc_obj)
    rows = []
    for name in sorted(set(mine_digests) | set(prod)):
        if name not in mine_digests:
            rows.append({'path': path, 'function': name,
                         'status': 'function_missing_in_independent'})
            continue
        digest = prod.setdefault(name, None)
        if digest is None:
            rows.append({'path': path, 'function': name,
                         'status': 'function_missing_in_production'})
            continue
        prod_digest = slice_exprs.digest(prod[name])
        row = {'path': path, 'function': name, 'status': 'compared',
               'independent_calls': mine_digests[name]['calls'],
               'production_calls': prod_digest['calls'],
               'digest_agree': mine_digests[name] == prod_digest,
               'count_agree':
                   mine_digests[name]['calls'] == prod_digest['calls']}
        rows.append(row)
    return rows


def detail(path, function, mine_sigs, doc_obj):
    """摘要不一致时的明细：两侧各多出哪些签名（各取前 5 条）。"""
    prod_sigs = prod_function_sigs(doc_obj).get(function, [])
    left = slice_exprs.canonical_counts(mine_sigs)
    right = slice_exprs.canonical_counts(prod_sigs)
    only_mine = sorted(k for k in left if left[k] > right.get(k, 0))
    only_prod = sorted(k for k in right if right[k] > left.get(k, 0))
    return {'path': path, 'function': function,
            'independent_only': only_mine[:5],
            'production_only': only_prod[:5],
            'independent_only_total': len(only_mine),
            'production_only_total': len(only_prod)}


def attach_details(rows, sources, docs):
    """对摘要不一致的行补明细（sources: path → 源码文本；docs: path → V2 文档）。"""
    out = []
    for row in rows:
        if row['status'] == 'compared' and not row['digest_agree']:
            sigs = slice_exprs.function_sigs(sources[row['path']])
            out.append(dict(row, detail=detail(row['path'], row['function'],
                                               sigs.get(row['function'], []),
                                               docs[row['path']])))
        else:
            out.append(row)
    return out


def summarize(rows):
    statuses = {}
    for row in rows:
        statuses[row['status']] = statuses.get(row['status'], 0) + 1
    compared = [r for r in rows if r['status'] == 'compared']
    return {'statuses': dict(sorted(statuses.items())),
            'functions_compared': len(compared),
            'digest_agree': sum(1 for r in compared if r['digest_agree']),
            'count_agree': sum(1 for r in compared if r['count_agree']),
            'calls_independent': sum(r['independent_calls'] for r in compared),
            'calls_production': sum(r['production_calls'] for r in compared)}


# ---- 负控制：在独立侧注入已知错误 ----

def negative_drop_argument(mine_sigs):
    """删掉一个实参 → 摘要应不一致。

    必须先挑一个**确实有实参**的调用：对零参调用做「删实参」是空改动，控制会假阴性。
    找不到有参调用时如实记 `detected: False` 并给原因，不伪装成检出。
    """
    mutated = copy.deepcopy(mine_sigs)
    for name, sigs in mutated.items():
        for index, target in enumerate(sigs):
            args = target[3] if target[0] == 'invoke' else (
                target[2] if target[0] == 'call' else ())
            if not args:
                continue
            before = repr(target)
            if target[0] == 'call':
                mutated[name][index] = ('call', target[1], args[:-1])
            else:
                mutated[name][index] = ('invoke', target[1], target[2],
                                        args[:-1])
            return {'name': 'drop_argument', 'function': name,
                    'index': index, 'before': before,
                    'after': repr(mutated[name][index]),
                    'expected': 'digest_disagrees', 'mutated': mutated}
    return {'name': 'drop_argument', 'expected': 'digest_disagrees',
            'detected': False, 'reason': 'no_call_with_arguments',
            'mutated': mine_sigs}


def negative_swap_receiver(mine_sigs):
    """把调用接收者换成另一个名字 → 摘要应不一致。"""
    mutated = copy.deepcopy(mine_sigs)
    name = next(n for n, sigs in mutated.items()
                if any(s[0] == 'invoke' for s in sigs))
    index = next(i for i, s in enumerate(mutated[name]) if s[0] == 'invoke')
    before = mutated[name][index]
    method = before[2]
    mutated[name][index] = ('invoke', ('name', 'invented_receiver'), method,
                            before[3])
    return {'name': 'swap_receiver', 'function': name, 'before': repr(before),
            'after': repr(mutated[name][index]),
            'expected': 'digest_disagrees', 'mutated': mutated}


def negative_invent_call(mine_sigs):
    """凭空加一个调用 → 条数应不一致。"""
    mutated = copy.deepcopy(mine_sigs)
    name = next(iter(mutated))
    mutated[name].append(('call', ('name', 'invented_call'), ()))
    return {'name': 'invent_call', 'function': name,
            'before': len(mutated[name]) - 1, 'after': len(mutated[name]),
            'expected': 'count_disagrees', 'mutated': mutated}


def run_negatives(path, sigs, doc_obj):
    cases = {}
    for factory in (negative_drop_argument, negative_swap_receiver,
                    negative_invent_call):
        case = factory(sigs)
        mine_digests = {k: slice_exprs.digest(v) for k, v in
                        case['mutated'].items()}
        rows = compare_script(path, mine_digests, doc_obj)
        summary = summarize(rows)
        detected = summary['digest_agree'] < summary['functions_compared']
        cases[case['name']] = {'function': case['function'],
                               'before': case['before'],
                               'after': case['after'],
                               'expected': case['expected'],
                               'detected': bool(detected),
                               'observed': summary}
    return cases
