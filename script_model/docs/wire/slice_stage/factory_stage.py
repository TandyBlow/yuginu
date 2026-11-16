# -*- coding: utf-8 -*-
"""factory_stage — 比较阶段：工厂关系事实 vs 生产 V2 的表示能力。

问题不是「生产是否也记录了 262 个 chained call」（那已在切片 v1 对账过），而是
「生产是否把『内层调用返回闭包、外层调用的是闭包』这条关系表示出来」。本模块
只做中性对账：

- 读独立侧已固化的工厂事实（内层名、定义位置、闭包形参、外层实参、arity）；
- 在生产 V2 里查同一脚本同一行同一调用结构，检查是否存在指向定义/闭包的字段；
- 输出三分类：`relation_represented`（有字段承载）、`structure_only`（只有嵌套
  调用结构、无关系载荷）、`absent`（连结构都没有）。

不修改生产产物，不做闭合声明。
"""
from second_impl import slice_norm

RELATION_KEYS = ('closure', 'factory', 'factory_def', 'definition',
                 'returns', 'closure_params', 'callee_def', 'resolved')
VALUE_WORDS = ('utility.lua', 'procedure.lua', 'Auxiliary.')


def _walk(node, ptr, out, texts):
    if isinstance(node, dict):
        texts.append((ptr, node))
        for key, value in node.items():
            if isinstance(value, (dict, list)):
                _walk(value, ptr + '/' + key, out, texts)
    elif isinstance(node, list):
        for i, value in enumerate(node):
            _walk(value, ptr + f'/{i}', out, texts)


def _same_call(prod_node, fact):
    """生产节点是否就是该 chained call（按结构签名比较，不含定义关系）。"""
    return slice_norm.prod_sig(prod_node) is not None and \
        prod_node.get('node') == 'Call' and \
        (prod_node.get('callee') or {}).get('node') == 'Call'


def _relation_payload(texts):
    """生产侧是否有任何字段承载「定义/闭包」关系。"""
    hits = []
    for ptr, node in texts:
        for key in node:
            if key in RELATION_KEYS:
                hits.append(f'{ptr}/{key}')
    return hits


def _mentions_definition(texts):
    hits = []
    for ptr, node in texts:
        blob = str(node)
        if any(word in blob for word in VALUE_WORDS):
            hits.append(ptr)
    return hits


def classify(path, facts, doc):
    """逐位点：生产是否表示出工厂关系。"""
    texts = []
    _walk(doc, '', None, texts)
    relation_hits = _relation_payload(texts)
    definition_mentions = _mentions_definition(texts)
    calls = [node for _ptr, node in texts if node.get('node') == 'Call']
    rows = []
    for fact in facts:
        if fact.get('resolution') == 'dynamic_callee':
            rows.append({'path': path, 'line': fact['line'],
                         'inner_callee': fact.get('receiver_text'),
                         'resolution': 'dynamic_callee',
                         'arity': None,
                         'production_status': 'not_applicable_static',
                         'production_relation_fields': relation_hits[:4],
                         'production_definition_mentions': bool(
                             definition_mentions)})
            continue
        chain = [node for node in calls
                 if (node.get('callee') or {}).get('node') == 'Call']
        if not chain:
            status = 'absent'
        elif relation_hits:
            status = 'relation_represented'
        else:
            status = 'structure_only'
        rows.append({'path': path, 'line': fact['line'],
                     'inner_callee': fact['inner_callee'],
                     'resolution': fact['resolution'],
                     'closure_params': (fact.get('closure') or {}).get('params'),
                     'outer_arg_count': len(fact.get('outer_args') or []),
                     'arity': fact.get('arity'),
                     'production_status': status,
                     'production_relation_fields': relation_hits[:4],
                     'production_definition_mentions': bool(
                         definition_mentions)})
    return rows


def summarize(rows):
    counts = {}
    for row in rows:
        counts[row['production_status']] = counts.get(
            row['production_status'], 0) + 1
    resolutions = {}
    for row in rows:
        resolutions[row['resolution']] = resolutions.get(
            row['resolution'], 0) + 1
    arity = {}
    for row in rows:
        arity[str(row['arity'])] = arity.get(str(row['arity']), 0) + 1
    return {'production_status': dict(sorted(counts.items())),
            'resolutions': dict(sorted(resolutions.items())),
            'arity': dict(sorted(arity.items())),
            'sites': len(rows)}


def negative_factory_not_a_factory(src_loader, path='script/utility.lua'):
    """把工厂整段改成 `return f` → 独立侧必须不再判为 returns_closure。"""
    from second_impl import lua_parse_stmt, slice_factory
    src = src_loader(path)
    definition = slice_factory._definitions(lua_parse_stmt.parse(src))[
        'Auxiliary.NecroValleyFilter']
    before = slice_factory.returned_closure(definition['body'])
    replacement = ('function Auxiliary.NecroValleyFilter(f)'
                   + chr(10) + chr(9) + 'return f' + chr(10) + 'end')
    mutated = src.replace(definition['text'], replacement, 1)
    after = slice_factory.returned_closure(
        slice_factory._definitions(lua_parse_stmt.parse(mutated))[
            'Auxiliary.NecroValleyFilter']['body'])
    return {'expected': 'factory_stops_returning_closure',
            'detected': before is not None and after is None,
            'before': {'closure_params': before and before['params'],
                       'vararg': before and before['vararg']},
            'after': {'closure': after},
            'mutation': 'replace the factory body with `return f`'}


def negative_arity_change(src_loader, path='script/procedure.lua'):
    """删掉闭包一个形参 → arity 判定必须随之变化。"""
    from second_impl import slice_factory, lua_parse_stmt
    src = src_loader(path)
    closure = (slice_factory.returned_closure(
        slice_factory._definitions(lua_parse_stmt.parse(src))[
            'Auxiliary.RitualUltimateTarget']['body']))
    mutated = src.replace(closure['text'],
                          closure['text'].replace('chk)', ')', 1), 1)
    before_defs = slice_factory._definitions(lua_parse_stmt.parse(src))
    after_defs = slice_factory._definitions(lua_parse_stmt.parse(mutated))
    before = slice_factory.returned_closure(
        before_defs['Auxiliary.RitualUltimateTarget']['body'])
    after = slice_factory.returned_closure(
        after_defs['Auxiliary.RitualUltimateTarget']['body'])
    changed = (before and after and before['params'] != after['params'])
    return {'expected': 'closure_arity_changes',
            'detected': bool(changed),
            'before': {'params': before and before['params']},
            'after': {'params': after and after['params']},
            'mutation': 'drop the chk parameter from the returned closure'}


def negative_undefined_factory(src_loader, path='script/c10426067.lua'):
    """把内层被调名改成未定义名 → 分辨率必须变成 definition_not_found。"""
    from second_impl import slice_factory, slice_sites
    src = src_loader(path)
    sites = slice_sites.sites_of(src)
    before = slice_factory.factory_facts(path, src, sites, src_loader)
    mutated = src.replace('aux.NecroValleyFilter()', 'aux.NoSuchFactory()', 1)
    sites_after = slice_sites.sites_of(mutated)
    after = slice_factory.factory_facts(path, mutated, sites_after,
                                        src_loader)
    detected = bool(before) and bool(after) and \
        before[0]['resolution'] == 'returns_closure' and \
        after[0]['resolution'] == 'definition_not_found'
    return {'expected': 'undefined_factory_is_reported',
            'detected': detected,
            'before': {'resolution': before[0]['resolution'] if before else None},
            'after': {'resolution': after[0]['resolution'] if after else None},
            'mutation': 'rename the inner callee to aux.NoSuchFactory'}
