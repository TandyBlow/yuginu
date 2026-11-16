# -*- coding: utf-8 -*-
"""compare_stage — 比较阶段：独立提取结果 vs 生产 V2（数据流分开）。

独立性边界：本模块是**比较阶段**（位于独立包之外，故可读生产 V2），允许读取生产 V2 结构；它不把生产答案回喂
给独立提取端。独立端的位点、签名与上下文在比较前已固定并记入产物，比较只做
中性对账。

对账口径（逐位点）：
- 生产侧在同源行上找一个同类形状、且归一签名与独立端**全等**的节点；
- 记录「独立有、生产无」「签名不等」「生产有、独立无」三类差异；
- 上下文关系单列：所属函数是否一致、位点是否落在 if 条件内（独立端观测）。
未覆盖：循环深度不对账；V2 不保存字面量原拼写（十六进制/浮点），数值相等即
视为一致，写法差异单独计数，不并入语义差异。
"""
import json
import pathlib

from second_impl import slice_norm, slice_sites

from . import prod_nodes

KINDS = prod_nodes.KINDS

TARGET_METHODS = ('RDComplete', 'CalculateDamage')


def _mine_sig_of(site, ast_calls):
    """独立位点的归一签名：按调用文本在独立 AST 里取同一节点。"""
    for node in ast_calls:
        if node.get('text') == site['call_text'] and \
                node.get('line') == site['line']:
            return slice_norm.mine_sig(node)
    return ('missing',)


def _function_of_ptr(ptr):
    parts = ptr.split('/')
    if len(parts) > 2 and parts[1] == 'functions':
        return parts[2]
    return None


def compare_script(path, mine_sites, prod_calls, ast_calls, line_of_span):
    """单脚本中性对账 → 结果行列表（签名为主键，位置/上下文单列）。"""
    results = []
    used = set()
    for index, site in enumerate(mine_sites):
        sig = _mine_sig_of(site, ast_calls)
        equal = [row for row in prod_calls if row['ptr'] not in used and
                 slice_norm.prod_sig(row['node']) == sig]
        same_fn = [row for row in equal
                   if _function_of_ptr(row['ptr']) == site.get('function')]
        same_line = [row for row in same_fn
                     if line_of_span(row['node'].get('span')) == site['line']]
        match = (same_line or same_fn or equal or [None])[0]
        if match is not None:
            used.add(match['ptr'])
            span_line = line_of_span(match['node'].get('span'))
            results.append({'status': 'matched', 'path': path,
                            'index': index, 'line': site['line'],
                            'shape': site['shape'], 'ptr': match['ptr'],
                            'function_agrees': _function_of_ptr(
                                match['ptr']) == site.get('function'),
                            'line_agrees': (span_line is None or
                                            span_line == site['line']),
                            'in_condition_agrees': (
                                bool(site.get('in_condition')) ==
                                ('/cond' in match['ptr'])),
                            'signature': repr(sig)})
            continue
        near = [row for row in prod_calls if row['ptr'] not in used and
                prod_nodes._prod_shape(row['node']) == site['shape'] and
                _function_of_ptr(row['ptr']) == site.get('function')]
        if site['shape'] in ('field_call', 'method_call'):
            near = [row for row in near
                    if prod_nodes._prod_method(row['node']) == site.get('method')]
        if near:
            used.add(near[0]['ptr'])
            results.append({'status': 'signature_mismatch', 'path': path,
                            'index': index, 'line': site['line'],
                            'shape': site['shape'], 'ptr': near[0]['ptr'],
                            'mine_signature': repr(sig),
                            'prod_signature': repr(
                                slice_norm.prod_sig(near[0]['node'])),
                            'call_text': site['call_text']})
        else:
            results.append({'status': 'missing_in_production', 'path': path,
                            'index': index, 'line': site['line'],
                            'shape': site['shape'],
                            'call_text': site['call_text'],
                            'signature': repr(sig)})
    for row in prod_calls:
        if row['ptr'] in used:
            continue
        shape = prod_nodes._prod_shape(row['node'])
        if shape not in ('call_of_call', 'index_call'):
            continue
        results.append({'status': 'production_only', 'path': path,
                        'ptr': row['ptr'],
                        'line': line_of_span(row['node'].get('span')),
                        'shape': shape,
                        'signature': repr(slice_norm.prod_sig(row['node']))})
    return results


def compare_paths(paths, loader, doc_loader, progress=50):
    """逐脚本比较；loader(path) → Lua 源，doc_loader(path) → V2 文档。"""
    rows = []
    done = 0
    for path in paths:
        src = loader(path)
        doc = doc_loader(path)
        mine = slice_sites.sites_of(src)
        ast_calls = slice_sites.call_nodes(src)
        calls = prod_nodes.production_calls(doc)
        rows.extend(compare_script(path, _slice_only(mine), calls, ast_calls,
                                   _line_of_span))
        done += 1
        if progress and done % progress == 0:
            print(f'compared {done} scripts', flush=True)
    return rows


def _line_of_span(span):
    return None if span is None else span + 1


def _slice_only(sites, methods=None):
    """切片位点子集：动态形状；给了 methods 时再带上这些引擎方法调用。"""
    methods = set(methods or ())
    kept = []
    for site in sites:
        if site['shape'] in ('call_of_call', 'index_call'):
            kept.append(site)
        elif methods and site.get('method') in methods:
            kept.append(site)
    return kept


def summarize(rows, methods=('RDComplete', 'CalculateDamage')):
    counts = {}
    for row in rows:
        counts[row['status']] = counts.get(row['status'], 0) + 1
    context = {'function_agrees': sum(1 for r in rows
                                      if r.get('function_agrees')),
                'function_disagrees': sum(1 for r in rows if
                                          r.get('function_agrees') is False),
                'condition_agrees': sum(1 for r in rows
                                        if r.get('in_condition_agrees')),
                'condition_disagrees': sum(1 for r in rows
                                           if r.get('in_condition_agrees')
                                           is False)}
    return {'statuses': dict(sorted(counts.items())), 'context': context}


def endpoint_rows(rows, methods=('RDComplete', 'CalculateDamage')):
    """G-review 族的对账行（按方法名筛）。"""
    return [row for row in rows if row.get('shape') in ('field_call',
                                                        'method_call') and
            any(f'"{m}"' in row.get('call_text', '') or
                f".{m}" in row.get('call_text', '') for m in methods)]


def dump(rows, path):
    path = pathlib.Path(path)
    path.write_text('\n'.join(json.dumps(row, ensure_ascii=False,
                                         sort_keys=True)
                              for row in rows) + '\n',
                    encoding='utf-8', newline='\n')
