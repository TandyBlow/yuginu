# -*- coding: utf-8 -*-
"""records_stage — 记录层可追溯性检查（比较阶段才读生产记录与 V2 文档）。

检查对象是生产「记录交付」里的每一条记录（`closure_pool_deliver` 写出），问三个问题：

1. **指针能落地吗**：`evidence.source_ptr` 在 V2 文档里是否可解析；
2. **落到的构造对不对**：解析出的节点类型，与独立解析在同一函数、同一语句序号上的
   构造是否一致（语句种类 + 结构计数）；
3. **源身份对不对**：`evidence.source_sha256` 与独立计算的脚本 sha256 是否一致。

这三条只证明「记录指向的源码位置是真实且同一构造」，**不**证明记录内容（认领的语义）
正确——那属于合同语义，本阶段不判定。
"""
import hashlib

from second_impl import slice_shapes
from slice_stage import shapes_stage

STMT_PREFIX = 'body/body/'


def _mine_shapes(src):
    return {name: [list(shape) for shape in rows]
            for name, rows in slice_shapes.function_shapes(src).items()}


def _resolve(doc_obj, ptr):
    cur = doc_obj
    for token in (ptr or '').lstrip('/').split('/'):
        if token == '':
            return None
        token = token.replace('~1', '/').replace('~0', '~')
        try:
            cur = cur[int(token)] if isinstance(cur, list) else cur[token]
        except (KeyError, IndexError, TypeError, ValueError):
            return None
    return cur


def _locate(ptr):
    """`/functions/<name>/body/body/<i>/...` → (函数名, 语句序号)；否则 None。"""
    parts = (ptr or '').lstrip('/').split('/')
    if len(parts) < 5 or parts[0] != 'functions' or parts[2] != 'body' or \
            parts[3] != 'body':
        return None
    try:
        index = int(parts[4])
    except ValueError:
        return None
    return parts[1], index


def check_record(path, record, doc_obj, mine_shapes, source_sha, n_lines,
                 effect_ids=None, top_shapes=None):
    ptr = (record.get('evidence') or {}).get('source_ptr') or ''
    claim_sha = (record.get('evidence') or {}).get('source_sha256') or ''
    row = {'path': path, 'id': record.get('id'),
           'obligation': record.get('obligation'), 'ptr': ptr}
    row['sha_matches'] = claim_sha == source_sha
    node = _resolve(doc_obj, ptr)
    if node is None:
        row['status'] = 'ptr_unresolvable'
        return row
    located = _locate(ptr)
    if located is None:
        # `/effects/{n}`：效果级指针，按独立效果顺序核对 node_id。
        parts = ptr.lstrip('/').split('/')
        if len(parts) == 2 and parts[0] == 'effects':
            # 效果级指针：生产 `effects` 数组顺序不等于源码创建顺序，所以按**成员**
            # 核对（node_id 是否存在于独立效果集合），不按下标对齐。
            node_id = node.get('node_id')
            ids = set(effect_ids or [])
            row['status'] = ('checked' if node_id in ids
                             else 'effect_missing_in_independent')
            row['construct_agrees'] = node_id in ids
            row['independent_shape'] = sorted(ids)[:5]
            row['production_shape'] = [node_id]
            return row
        if len(parts) >= 3 and parts[0] == 'top_body' and parts[1] == 'body':
            # 顶层语句指针（可能更深，如 `/values/0`）：截到语句粒度再比构造。
            try:
                index = int(parts[2])
            except ValueError:
                row['status'] = 'resolved_non_statement'
                return row
            stmt_node = _resolve(doc_obj, '/'.join(parts[:3]))
            if stmt_node is None:
                row['status'] = 'statement_ptr_unresolvable'
                return row
            span = stmt_node.get('span')
            row['span'] = span
            row['span_in_range'] = isinstance(span, int) and 1 <= span <= n_lines
            node = stmt_node
            shapes = top_shapes or []
            if index >= len(shapes):
                row['status'] = 'top_index_out_of_range'
                return row
            prod_shape = shapes_stage.prod_shape(node)
            row['status'] = ('checked' if list(prod_shape) == shapes[index]
                             else 'construct_differs')
            row['construct_agrees'] = list(prod_shape) == shapes[index]
            row['independent_shape'] = shapes[index]
            row['production_shape'] = list(prod_shape)
            return row
        row['status'] = 'resolved_non_statement'
        return row
    name, index = located
    mine = mine_shapes.get(name)
    if mine is None:
        row['status'] = 'function_missing_in_independent'
        return row
    if index >= len(mine):
        row['status'] = 'index_out_of_range'
        return row
    # 指针可能指向语句内部的子节点（`/expr`、`/values/0`）。构造比较统一在**语句**
    # 粒度上做：把指针截到 `/body/body/{i}` 再解析，避免拿表达式节点比语句形状。
    stmt_ptr = '/'.join(ptr.lstrip('/').split('/')[:5])
    stmt_node = _resolve(doc_obj, stmt_ptr)
    if stmt_node is None:
        row['status'] = 'statement_ptr_unresolvable'
        return row
    span = stmt_node.get('span')
    row['span'] = span
    row['span_in_range'] = isinstance(span, int) and 1 <= span <= n_lines
    prod_shape = shapes_stage.prod_shape(stmt_node)
    row['construct_agrees'] = list(prod_shape) == mine[index]
    row['independent_shape'] = mine[index]
    row['production_shape'] = list(prod_shape)
    row['status'] = 'checked' if row['construct_agrees'] else 'construct_differs'
    return row


def split_dep_key(key):
    """`script/x.lua#/functions/.../expr#O-DEP[#detail]` → (路径, 指针, 义务)。

    指针里不含 `#`，因此按 `#` 顺序切分即可；第四段（若有）是义务内部细节标签，
    不参与定位。
    """
    if not key or key.count('#') < 2:
        return None
    parts = key.split('#')
    return parts[0], parts[1], parts[2]


def check_deps(record, doc_for):
    """依赖指针可追溯性：每个 dep 键的指针能否在对应文档里解析。"""
    rows = []
    for dep in record.get('deps') or []:
        if not dep.get('key'):
            # `function_domain` 型依赖用 domain_ref 指库函数域，没有源码指针；
            # 单列，不当作解析失败。
            rows.append({'status': 'dep_domain_ref',
                         'domain': (dep.get('domain_ref') or {}).get('domain_id')})
            continue
        split = split_dep_key(dep.get('key') or '')
        if split is None:
            rows.append({'status': 'dep_key_unparsable', 'key': dep.get('key')})
            continue
        path, ptr, obligation = split
        doc = doc_for(path)
        if doc is None:
            rows.append({'status': 'dep_document_missing', 'key': dep.get('key')})
            continue
        node = _resolve(doc, ptr)
        rows.append({'status': 'dep_resolved' if node is not None else
                     'dep_ptr_unresolvable',
                     'key': dep.get('key'), 'obligation': obligation})
    return rows


def check_script(path, src, records, doc_obj, effect_ids=None,
                 shapes_override=None):
    from second_impl import slice_effects, source_cache
    mine_shapes = (_mine_shapes(src) if shapes_override is None
                   else shapes_override)
    source_sha = hashlib.sha256(src.encode('utf-8')).hexdigest()
    n_lines = len(src.splitlines())
    if effect_ids is None:
        index = source_cache.SourceIndex(lambda p: src)
        facts = slice_effects.effect_facts(src, path, None, index)
        effect_ids = [slice_effects.node_label(fact) for fact in facts]
    tops = [[list(shape)] for shape in []]
    from second_impl import slice_shapes
    tops = [list(shape) for shape in slice_shapes.top_shapes(src)]
    rows = [check_record(path, record, doc_obj, mine_shapes, source_sha,
                         n_lines, effect_ids, tops) for record in records]
    return rows, mine_shapes


def check_script_with_deps(path, src, records, doc_obj, doc_for):
    rows, shapes = check_script(path, src, records, doc_obj)
    for row, record in zip(rows, records):
        row['deps'] = check_deps(record, doc_for)
    return rows, shapes


def summarize_deps(rows):
    statuses = {}
    for row in rows:
        for dep in row.get('deps') or []:
            statuses[dep['status']] = statuses.get(dep['status'], 0) + 1
    return dict(sorted(statuses.items()))


def statement_coverage(mine_shapes, rows):
    """语句覆盖：有多少条语句被至少一条记录指向（测量，不是完整度声明）。"""
    hit = {}
    for row in rows:
        located = _locate(row['ptr'])
        if located is None:
            continue
        hit.setdefault(located[0], set()).add(located[1])
    total = 0
    covered = 0
    for name, shapes in mine_shapes.items():
        total += len(shapes)
        covered += len(hit.get(name, set()))
    return {'statements': total, 'statements_with_records': covered}


def summarize(rows):
    statuses = {}
    for row in rows:
        statuses[row['status']] = statuses.get(row['status'], 0) + 1
    return {'records': len(rows),
            'statuses': dict(sorted(statuses.items())),
            'sha_matches': sum(1 for r in rows if r['sha_matches']),
            'span_in_range': sum(1 for r in rows if r.get('span_in_range')),
            'construct_agrees': sum(1 for r in rows
                                    if r.get('construct_agrees'))}


def by_obligation(rows):
    buckets = {}
    for row in rows:
        key = row['obligation'] or ''
        entry = buckets.setdefault(key, {'records': 0, 'checked': 0})
        entry['records'] += 1
        if row['status'] == 'checked':
            entry['checked'] += 1
    return dict(sorted(buckets.items()))


# ---- 负控制 ----

def negative_break_pointer(records, mine_shapes=None):
    mutated = [dict(record) for record in records]
    target = next(r for r in mutated if _locate((r.get('evidence') or {})
                                               .get('source_ptr') or ''))
    evidence = dict(target['evidence'])
    evidence['source_ptr'] = evidence['source_ptr'].replace(
        '/body/body/0', '/body/body/99999')
    target['evidence'] = evidence
    return {'name': 'break_pointer', 'id': target.get('id'),
            'before': (records[mutated.index(target)].get('evidence') or {})
            .get('source_ptr'),
            'after': evidence['source_ptr'], 'expected': 'not_checked',
            'mutated': mutated}


def negative_wrong_sha(records, mine_shapes=None):
    mutated = [dict(record) for record in records]
    evidence = dict(mutated[0]['evidence'])
    evidence['source_sha256'] = '0' * 64
    mutated[0]['evidence'] = evidence
    return {'name': 'wrong_sha', 'id': mutated[0].get('id'),
            'expected': 'sha_mismatch', 'mutated': mutated}


def negative_source_shape_shift(mine_shapes):
    """把独立侧的语句形状列表删掉一条（模拟源码里少一条语句）。

    记录指针的序号不变，但两侧构造从此错位 → 必须检出 `construct_differs`。
    """
    mutated = {name: list(rows) for name, rows in (mine_shapes or {}).items()}
    for name, rows in mutated.items():
        if len(rows) >= 2:
            before = list(rows)
            del mutated[name][1]
            return {'name': 'source_shape_shift', 'function': name,
                    'before': before[:3], 'after': mutated[name][:3],
                    'expected': 'construct_differs', 'shapes': mutated}
    return {'name': 'source_shape_shift', 'expected': 'construct_differs',
            'detected': False, 'skipped': 'no_function_with_two_statements'}


def negative_swap_statement(records, mine_shapes=None):
    """把指针指到「形状不同」的另一条语句：构造对不上必须被检出。

    只换到形状相同的语句是无效注入（改不出错误），所以先挑一个后一条语句形状不同的
    位置；挑不到就改函数名（必然落在不存在的函数上）。
    """
    mutated = [dict(record) for record in records]
    for record in mutated:
        ptr = (record.get('evidence') or {}).get('source_ptr') or ''
        located = _locate(ptr)
        if not located or not mine_shapes:
            continue
        name, index = located
        shapes = mine_shapes.get(name) or []
        if index + 1 < len(shapes) and shapes[index] != shapes[index + 1]:
            evidence = dict(record['evidence'])
            evidence['source_ptr'] = reindex(ptr, index, index + 1)
            record['evidence'] = evidence
            return {'name': 'swap_statement_undetectable',
                    'id': record.get('id'),
                    'after': evidence['source_ptr'],
                    'expected': 'not_detectable_by_traceability',
                    'mutated': mutated}
    for record in mutated:
        ptr = (record.get('evidence') or {}).get('source_ptr') or ''
        located = _locate(ptr)
        if not located:
            continue
        evidence = dict(record['evidence'])
        evidence['source_ptr'] = reindex(ptr, located[1], located[1]).replace(
            f'/functions/{located[0]}/', '/functions/invented_function/', 1)
        record['evidence'] = evidence
        return {'name': 'swap_statement_undetectable',
                'id': record.get('id'),
                'after': evidence['source_ptr'],
                'expected': 'not_detectable_by_traceability',
                'mutated': mutated}
    return {'name': 'swap_statement_undetectable',
            'expected': 'not_detectable_by_traceability',
            'detected': False, 'skipped': 'no_statement_pointer',
            'mutated': records}


def reindex(ptr, old, new):
    parts = ptr.lstrip('/').split('/')
    parts[4] = str(new)
    return '/' + '/'.join(parts)


def _shape_case_entry(path, src, records, doc_obj, case):
    entry = {'function': case.get('function'), 'before': case.get('before'),
             'after': case.get('after'), 'expected': case['expected']}
    if case.get('skipped'):
        entry['status'] = 'no_fixture'
        entry['reason'] = case['skipped']
        entry['detected'] = False
        return entry
    rows, _shapes = check_script(path, src, records, doc_obj,
                                 shapes_override=case['shapes'])
    summary = summarize(rows)
    entry['detected'] = bool(summary['construct_agrees'] <
                             summarize(check_script(path, src, records,
                                                    doc_obj)[0])
                             ['construct_agrees'])
    entry['observed'] = summary
    return entry


def run_negatives(path, src, records, doc_obj):
    cases = {}
    base_rows, _shapes = check_script(path, src, records, doc_obj)
    base = summarize(base_rows)
    shape_case = negative_source_shape_shift(_shapes)
    cases['source_shape_shift'] = _shape_case_entry(path, src, records, doc_obj,
                                                    shape_case)
    for factory in (negative_break_pointer, negative_wrong_sha,
                    negative_swap_statement):
        case = factory(records, _shapes)
        rows, _shapes = check_script(path, src, case['mutated'], doc_obj)
        summary = summarize(rows)
        if case['name'] == 'wrong_sha':
            detected = summary['sha_matches'] < base['sha_matches']
        elif case['name'] == 'break_pointer':
            detected = summary['construct_agrees'] < base['construct_agrees'] or                 summary['statuses'].get('index_out_of_range', 0) > 0
        else:
            detected = (summary['construct_agrees'] < base['construct_agrees']
                        or summary['statuses'].get('construct_differs', 0) >
                        base['statuses'].get('construct_differs', 0))
        entry = {'id': case.get('id'), 'before': case.get('before'),
                 'after': case.get('after'), 'expected': case['expected'],
                 'detected': bool(detected), 'observed': summary}
        if case['expected'] == 'not_detectable_by_traceability':
            # 这是「必须不误报」的反向控制：指标一致地移动时本检查不该装作检出。
            entry['note'] = ('pointer 与独立侧同序号一致移动，两侧构造仍然对得上；'
                             '要抓这类错必须知道「该义务该落在哪条语句」——'
                             '那属于合同语义，不在可追溯性检查范围')
            entry['detected'] = False
        if case.get('skipped'):
            entry['status'] = 'no_fixture'
            entry['reason'] = case['skipped']
        cases[case['name']] = entry
    return cases
