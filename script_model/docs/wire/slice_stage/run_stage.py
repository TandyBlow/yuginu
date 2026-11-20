# -*- coding: utf-8 -*-
"""run_stage — 比较阶段与负控制驱动（独立包之外，允许读生产 V2）。

命令（仓库根目录）：
    python -m script_model.docs.wire.slice_stage.run_stage compare   <extract.json> <out.jsonl>
    python -m script_model.docs.wire.slice_stage.run_stage negatives <out.json>

数据流边界：本模块读独立侧已固化的 extract 产物与固定源码，再读生产 V2 做中性
对账；不把生产结果回喂给独立提取端（提取已在前一阶段结束）。
"""
import hashlib
import json
import pathlib
import sys
import zipfile

from second_impl import slice_sites

from . import compare_stage, prod_nodes, negatives_stage

ZIP = 'D:/software/MDPro3/Data/script.zip'


def _source(path):
    with zipfile.ZipFile(ZIP) as archive:
        return archive.read(path).decode('utf-8')


def _sha(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()


def compare(extract_path, out_path):
    """比较阶段：独立结果 + 生产 V2 → 逐位点中性对账。"""
    from script_model.wire import closure_v2
    payload = json.loads(pathlib.Path(extract_path).read_text('utf-8'))
    rows = []
    for path in sorted(payload['sites']):
        src = _source(path)
        mine = payload['sites'][path]
        ast_calls = slice_sites.call_nodes(src)
        calls = prod_nodes.production_calls(closure_v2.doc(path))
        rows.extend(compare_stage.compare_script(
            path, compare_stage._slice_only(mine,
                                            compare_stage.TARGET_METHODS),
            calls, ast_calls, compare_stage._line_of_span))
    compare_stage.dump(rows, out_path)
    summary = compare_stage.summarize(rows)
    summary_path = pathlib.Path(out_path).with_suffix('.summary.json')
    summary_path.write_text(
        json.dumps({'schema': 'second-impl-slice-compare-v1',
                    'source': payload.get('source'),
                    'sites_considered': compare_stage.TARGET_METHODS,
                    'rows': len(rows), **summary},
                   ensure_ascii=False, sort_keys=True, indent=1) + chr(10),
        encoding='utf-8', newline=chr(10))
    print(json.dumps(summary, ensure_ascii=False))
    return 0


def negatives(out_path):
    """负控制：定点变异必须被独立端或比较端捕获。"""
    payload = negatives_stage.run_all(_source)
    payload['source'] = {'zip_sha256': _sha(ZIP)}
    pathlib.Path(out_path).write_text(
        json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=1)
        + chr(10), encoding='utf-8', newline=chr(10))
    print(json.dumps({k: v['detected'] for k, v in payload['cases'].items()}))
    return 0 if all(v['detected'] for v in payload['cases'].values()) else 1


def factory_compare(extract_path, out_path):
    """工厂关系对账：独立事实 + 生产 V2 → 逐位点三分类。"""
    from script_model.wire import closure_v2

    from . import factory_stage
    payload = json.loads(pathlib.Path(extract_path).read_text('utf-8'))
    rows = []
    for path in sorted(payload['facts']):
        rows.extend(factory_stage.classify(path, payload['facts'][path],
                                          closure_v2.doc(path)))
    pathlib.Path(out_path).write_text(
        chr(10).join(json.dumps(row, ensure_ascii=False, sort_keys=True)
                    for row in rows) + chr(10), encoding='utf-8',
        newline=chr(10))
    summary = factory_stage.summarize(rows)
    pathlib.Path(out_path).with_suffix('.summary.json').write_text(
        json.dumps({'schema': 'second-impl-factory-compare-v1',
                    'source': payload.get('source'), 'rows': len(rows),
                    **summary}, ensure_ascii=False, sort_keys=True, indent=1)
        + chr(10), encoding='utf-8', newline=chr(10))
    print(json.dumps(summary, ensure_ascii=False))
    return 0


def factory_negatives(out_path):
    """工厂关系切片的负控制。"""
    from . import factory_stage
    cases = {}
    for name, fn in (('factory_not_a_factory',
                      factory_stage.negative_factory_not_a_factory),
                     ('closure_arity_change',
                      factory_stage.negative_arity_change),
                     ('undefined_factory',
                      factory_stage.negative_undefined_factory)):
        cases[name] = fn(_source)
    payload = {'schema': 'second-impl-factory-negatives-v1',
               'source': {'zip_sha256': _sha(ZIP)},
               'cases': cases}
    pathlib.Path(out_path).write_text(
        json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=1)
        + chr(10), encoding='utf-8', newline=chr(10))
    print(json.dumps({k: v['detected'] for k, v in cases.items()}))
    return 0 if all(v['detected'] for v in cases.values()) else 1


def review_compare(extract_path, out_path):
    """G-review 对账：独立角色事实 + 生产 V2 handler 表。"""
    from script_model.wire import closure_v2

    from . import role_stage
    payload = json.loads(pathlib.Path(extract_path).read_text('utf-8'))
    rows = []
    for path in sorted(payload['facts']):
        rows.extend(role_stage.classify(path, payload['facts'][path],
                                       closure_v2.doc(path)))
    pathlib.Path(out_path).write_text(
        chr(10).join(json.dumps(row, ensure_ascii=False, sort_keys=True)
                     for row in rows) + chr(10), encoding='utf-8',
        newline=chr(10))
    summary = role_stage.summarize(rows)
    pathlib.Path(out_path).with_suffix('.summary.json').write_text(
        json.dumps({'schema': 'second-impl-review-compare-v1',
                    'source': payload.get('source'), 'rows': len(rows),
                    **summary}, ensure_ascii=False, sort_keys=True, indent=1)
        + chr(10), encoding='utf-8', newline=chr(10))
    print(json.dumps(summary, ensure_ascii=False))
    return 0


def review_negatives(out_path):
    """G-review 切片的负控制。"""
    from . import role_stage
    cases = {}
    for name, fn in (('wiring_removed', role_stage.negative_wiring_removed),
                     ('wiring_retargeted',
                      role_stage.negative_wiring_retargeted),
                     ('no_invented_roles',
                      role_stage.negative_no_invented_roles)):
        cases[name] = fn(_source)
    payload = {'schema': 'second-impl-review-negatives-v1',
               'source': {'zip_sha256': _sha(ZIP)},
               'cases': cases}
    pathlib.Path(out_path).write_text(
        json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=1)
        + chr(10), encoding='utf-8', newline=chr(10))
    print(json.dumps({k: v['detected'] for k, v in cases.items()}))
    return 0 if all(v['detected'] for v in cases.values()) else 1


def effects_compare(extract_path, out_path):
    """效果事实对账：独立效果身份/类型/码/装配序列 vs 生产 V2。"""
    from script_model.wire import closure_v2

    from . import effects_stage
    payload = json.loads(pathlib.Path(extract_path).read_text('utf-8'))
    rows = []
    for path in sorted(payload['facts']):
        rows.extend(effects_stage.compare_script(path, payload['facts'][path],
                                                 closure_v2.doc(path)))
    pathlib.Path(out_path).write_text(
        chr(10).join(json.dumps(row, ensure_ascii=False, sort_keys=True)
                     for row in rows) + chr(10), encoding='utf-8',
        newline=chr(10))
    summary = effects_stage.summarize(rows)
    pathlib.Path(out_path).with_suffix('.summary.json').write_text(
        json.dumps({'schema': 'second-impl-effects-compare-v1',
                    'source': payload.get('source'), 'rows': len(rows),
                    **summary}, ensure_ascii=False, sort_keys=True, indent=1)
        + chr(10), encoding='utf-8', newline=chr(10))
    print(json.dumps(summary, ensure_ascii=False))
    return 0 if not any(v for k, v in summary['statuses'].items()
                        if k != 'compared') else 1


def effects_negatives(out_path):
    """效果切片的负控制。"""
    from . import effects_stage
    cases = {}
    for name, fn in (('drop_settype', effects_stage.negative_drop_settype),
                     ('wrong_code', effects_stage.negative_wrong_code),
                     ('invent_effect', effects_stage.negative_invent_effect)):
        cases[name] = fn(_source)
    payload = {'schema': 'second-impl-effects-negatives-v1',
               'source': {'zip_sha256': _sha(ZIP)},
               'cases': cases}
    pathlib.Path(out_path).write_text(
        json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=1)
        + chr(10), encoding='utf-8', newline=chr(10))
    print(json.dumps({k: v['detected'] for k, v in cases.items()}))
    return 0 if all(v['detected'] for v in cases.values()) else 1


def shapes_compare(extract_path, out_path):
    """语句形状对账：独立形状序列 vs 生产 V2 语句序列。"""
    from script_model.wire import closure_v2

    from . import shapes_stage
    payload = json.loads(pathlib.Path(extract_path).read_text('utf-8'))
    rows = []
    for path in sorted(payload['shapes']):
        rows.extend(shapes_stage.compare_script(
            path, payload['shapes'][path], closure_v2.doc(path)))
    pathlib.Path(out_path).write_text(
        chr(10).join(json.dumps(row, ensure_ascii=False, sort_keys=True)
                     for row in rows) + chr(10), encoding='utf-8',
        newline=chr(10))
    summary = shapes_stage.summarize(rows)
    summary['differences_by_kind'] = shapes_stage.classify(rows)
    pathlib.Path(out_path).with_suffix('.summary.json').write_text(
        json.dumps({'schema': 'second-impl-shapes-compare-v1',
                    'source': payload.get('source'), 'rows': len(rows),
                    **summary}, ensure_ascii=False, sort_keys=True, indent=1)
        + chr(10), encoding='utf-8', newline=chr(10))
    print(json.dumps({'functions_compared': summary['functions_compared'],
                      'shape_agree': summary['shape_agree'],
                      'length_agree': summary['length_agree'],
                      'statuses': summary['statuses'],
                      'differences_by_kind': summary['differences_by_kind']},
                     ensure_ascii=False))
    return 0 if not [k for k in summary['statuses']
                     if k.startswith('function_missing')] else 1


def shapes_negatives(extract_path, out_path):
    """语句形状切片负控制：在独立侧注入已知错误，看本阶段是否检出。"""
    from script_model.wire import closure_v2

    from . import shapes_stage
    payload = json.loads(pathlib.Path(extract_path).read_text('utf-8'))
    cases = {}
    for path in sorted(payload['shapes'])[:3]:
        for name, case in shapes_stage.run_negatives(
                path, payload['shapes'][path], closure_v2.doc(path)).items():
            cases[f'{name}@{path}'] = case
    payload_out = {'schema': 'second-impl-shapes-negatives-v1',
                   'source': {'zip_sha256': _sha(ZIP)},
                   'cases': cases}
    pathlib.Path(out_path).write_text(
        json.dumps(payload_out, ensure_ascii=False, sort_keys=True, indent=1)
        + chr(10), encoding='utf-8', newline=chr(10))
    print(json.dumps({k: v['detected'] for k, v in cases.items()}))
    return 0 if all(v['detected'] for v in cases.values()) else 1


def exprs_compare(extract_path, out_path):
    """表达式内容对账：独立签名多重集摘要 vs 生产 V2（读源码仅为补差异明细）。"""
    import zipfile

    from script_model.wire import closure_v2

    from . import exprs_stage
    payload = json.loads(pathlib.Path(extract_path).read_text('utf-8'))
    digests = payload['digests']
    rows = []
    mismatched = []
    for path in sorted(digests):
        script_rows = exprs_stage.compare_script(path, digests[path],
                                                 closure_v2.doc(path))
        rows.extend(script_rows)
        if any(r['status'] == 'compared' and not r['digest_agree']
               for r in script_rows):
            mismatched.append(path)
    details = []
    if mismatched:
        with zipfile.ZipFile(ZIP) as archive:
            sources = {p: archive.read(p).decode('utf-8') for p in mismatched}
        docs = {p: closure_v2.doc(p) for p in mismatched}
        rows = exprs_stage.attach_details(rows, sources, docs)
        details = [r['detail'] for r in rows if r.get('detail')]
    pathlib.Path(out_path).write_text(
        chr(10).join(json.dumps(row, ensure_ascii=False, sort_keys=True)
                     for row in rows) + chr(10), encoding='utf-8',
        newline=chr(10))
    summary = exprs_stage.summarize(rows)
    summary['scripts_with_differences'] = len(mismatched)
    summary['details'] = details[:20]
    pathlib.Path(out_path).with_suffix('.summary.json').write_text(
        json.dumps({'schema': 'second-impl-exprs-compare-v1',
                    'source': payload.get('source'), 'rows': len(rows),
                    **summary}, ensure_ascii=False, sort_keys=True, indent=1)
        + chr(10), encoding='utf-8', newline=chr(10))
    print(json.dumps({k: summary[k] for k in
                      ('functions_compared', 'digest_agree', 'count_agree',
                       'calls_independent', 'calls_production',
                       'scripts_with_differences', 'statuses')},
                     ensure_ascii=False))
    return 0 if summary['digest_agree'] == summary['functions_compared'] and         not [k for k in summary['statuses'] if k.startswith('function_missing')]         else 1


def exprs_negatives(extract_path, out_path):
    """表达式切片负控制：在独立侧注入已知错误，看比较阶段是否检出。"""
    import zipfile

    from script_model.wire import closure_v2

    from . import exprs_stage
    payload = json.loads(pathlib.Path(extract_path).read_text('utf-8'))
    cases = {}
    with zipfile.ZipFile(ZIP) as archive:
        for path in sorted(payload['digests'])[:3]:
            src = archive.read(path).decode('utf-8')
            from second_impl import slice_exprs
            sigs = slice_exprs.function_sigs(src)
            for name, case in exprs_stage.run_negatives(
                    path, sigs, closure_v2.doc(path)).items():
                cases[f'{name}@{path}'] = case
    out = {'schema': 'second-impl-exprs-negatives-v1',
           'source': {'zip_sha256': _sha(ZIP)}, 'cases': cases}
    pathlib.Path(out_path).write_text(
        json.dumps(out, ensure_ascii=False, sort_keys=True, indent=1) + chr(10),
        encoding='utf-8', newline=chr(10))
    print(json.dumps({k: v['detected'] for k, v in cases.items()}))
    return 0 if all(v['detected'] for v in cases.values()) else 1


def registrations_compare(extract_path, out_path):
    """注册点对账：独立注册点（按效果聚合）vs 生产 V2 效果记录。"""
    from script_model.wire import closure_v2

    from . import registrations_stage
    payload = json.loads(pathlib.Path(extract_path).read_text('utf-8'))
    rows = []
    for path in sorted(payload['facts']):
        rows.extend(registrations_stage.compare_script(
            path, payload['facts'][path], closure_v2.doc(path)))
    pathlib.Path(out_path).write_text(
        chr(10).join(json.dumps(row, ensure_ascii=False, sort_keys=True)
                     for row in rows) + chr(10), encoding='utf-8',
        newline=chr(10))
    summary = registrations_stage.summarize(rows)
    summary['differences_by_kind'] = registrations_stage.classify(rows)
    pathlib.Path(out_path).with_suffix('.summary.json').write_text(
        json.dumps({'schema': 'second-impl-registrations-compare-v1',
                    'source': payload.get('source'), 'rows': len(rows),
                    **summary}, ensure_ascii=False, sort_keys=True, indent=1)
        + chr(10), encoding='utf-8', newline=chr(10))
    print(json.dumps(summary, ensure_ascii=False))
    return 0 if summary['agrees'] == summary['effects'] else 1


def registrations_negatives(extract_path, out_path):
    """注册点切片负控制：在独立侧注入已知错误，看比较阶段是否检出。"""
    from script_model.wire import closure_v2

    from . import registrations_stage
    payload = json.loads(pathlib.Path(extract_path).read_text('utf-8'))
    cases = {}
    paths = sorted(payload['facts'])
    for path in paths[:3]:
        for name, case in registrations_stage.run_negatives(
                path, payload['facts'][path], closure_v2.doc(path)).items():
            cases[f'{name}@{path}'] = case
    out = {'schema': 'second-impl-registrations-negatives-v1',
           'source': {'zip_sha256': _sha(ZIP)}, 'cases': cases}
    pathlib.Path(out_path).write_text(
        json.dumps(out, ensure_ascii=False, sort_keys=True, indent=1) + chr(10),
        encoding='utf-8', newline=chr(10))
    print(json.dumps({k: v['detected'] for k, v in cases.items()}))
    return 0 if all(v['detected'] for v in cases.values()) else 1


def top_shapes_compare(extract_path, out_path):
    """顶层语句形状对账：独立顶层形状 vs 生产 `top_body`。"""
    from script_model.wire import closure_v2

    from . import shapes_stage
    payload = json.loads(pathlib.Path(extract_path).read_text('utf-8'))
    rows = []
    for path in sorted(payload['tops']):
        rows.append(shapes_stage.compare_top(path, payload['tops'][path],
                                             closure_v2.doc(path)))
    pathlib.Path(out_path).write_text(
        chr(10).join(json.dumps(row, ensure_ascii=False, sort_keys=True)
                     for row in rows) + chr(10), encoding='utf-8',
        newline=chr(10))
    agree = sum(1 for r in rows if r['shape_agree'])
    length = sum(1 for r in rows if r['length_agree'])
    nonempty = [r for r in rows if r['independent_statements'] or
                r['production_statements']]
    summary = {'schema': 'second-impl-top-shapes-compare-v1',
               'source': payload.get('source'), 'scripts': len(rows),
               'scripts_shape_agree': agree, 'scripts_length_agree': length,
               'scripts_with_statements': len(nonempty),
               'scripts_with_statements_agree':
                   sum(1 for r in nonempty if r['shape_agree']),
               'statements_independent': sum(r['independent_statements']
                                             for r in rows),
               'statements_production': sum(r['production_statements']
                                            for r in rows)}
    pathlib.Path(out_path).with_suffix('.summary.json').write_text(
        json.dumps(summary, ensure_ascii=False, sort_keys=True, indent=1)
        + chr(10), encoding='utf-8', newline=chr(10))
    print(json.dumps({k: summary[k] for k in
                      ('scripts', 'scripts_with_statements',
                       'scripts_with_statements_agree',
                       'statements_independent', 'statements_production')},
                     ensure_ascii=False))
    return 0 if agree == len(rows) else 1


def literals_compare(extract_path, out_path):
    """字面量值对账：独立值多重集 vs 生产 V2 `Lit`。"""
    from script_model.wire import closure_v2

    from . import literals_stage
    payload = json.loads(pathlib.Path(extract_path).read_text('utf-8'))
    rows = []
    for path in sorted(payload['facts']):
        mine = {}
        for name, entries in payload['facts'][path].items():
            restored = []
            for key, kind, text in entries:
                restored.append((_value_from_key(key), kind, text))
            mine[name] = restored
        script_rows = literals_stage.compare_script(path, mine,
                                                    closure_v2.doc(path))
        rows.extend(script_rows)
    pathlib.Path(out_path).write_text(
        chr(10).join(json.dumps(row, ensure_ascii=False, sort_keys=True)
                     for row in rows) + chr(10), encoding='utf-8',
        newline=chr(10))
    summary = literals_stage.summarize(rows)
    summary['source'] = payload.get('source')
    pathlib.Path(out_path).with_suffix('.summary.json').write_text(
        json.dumps({'schema': 'second-impl-literals-compare-v1', **summary},
                   ensure_ascii=False, sort_keys=True, indent=1) + chr(10),
        encoding='utf-8', newline=chr(10))
    print(json.dumps({k: summary[k] for k in
                      ('functions_compared', 'values_agree', 'count_agree',
                       'literals_independent', 'literals_production',
                       'statuses')}, ensure_ascii=False))
    return 0 if summary['values_agree'] == summary['functions_compared'] else 1


def _value_from_key(key):
    """落盘的比较键 → 值签名（只为对账复原，不参与判定）。"""
    if key == 'nil':
        return ('nil',)
    head, _, rest = key.partition(':')
    if head == 'bool':
        return ('bool', rest == 'True')
    if head == 'string':
        return ('string', rest)
    if head == 'unknown':
        return ('unknown', rest)
    if head == 'raw':
        return (None, rest)
    if head == 'int':
        return (True, int(rest))
    if head == 'float':
        return (False, float(rest))
    return ('unknown', key)


def literals_negatives(extract_path, out_path):
    """字面量切片负控制。"""
    from script_model.wire import closure_v2

    from . import literals_stage
    payload = json.loads(pathlib.Path(extract_path).read_text('utf-8'))
    cases = {}
    for path in sorted(payload['facts'])[:3]:
        mine = {}
        for name, entries in payload['facts'][path].items():
            mine[name] = [(_value_from_key(key), kind, text)
                          for key, kind, text in entries]
        for name, case in literals_stage.run_negatives(
                path, mine, closure_v2.doc(path)).items():
            cases[f'{name}@{path}'] = case
    out = {'schema': 'second-impl-literals-negatives-v1',
           'source': {'zip_sha256': _sha(ZIP)}, 'cases': cases}
    pathlib.Path(out_path).write_text(
        json.dumps(out, ensure_ascii=False, sort_keys=True, indent=1) + chr(10),
        encoding='utf-8', newline=chr(10))
    print(json.dumps({k: v['detected'] for k, v in cases.items()}))
    # `no_fixture` 是「本脚本没有可注入的对象」，不算失败，也不算检出。
    return 0 if all(v['detected'] or v.get('status') == 'no_fixture'
                    for v in cases.values()) else 1


def binding_compare(extract_path, out_path):
    """形参对账：独立形参序列 vs 生产 `functions[].params`。"""
    from script_model.wire import closure_v2

    from . import binding_stage
    payload = json.loads(pathlib.Path(extract_path).read_text('utf-8'))
    rows = []
    for path in sorted(payload['facts']):
        rows.extend(binding_stage.compare_script(
            path, payload['facts'][path]['functions'], closure_v2.doc(path)))
    pathlib.Path(out_path).write_text(
        chr(10).join(json.dumps(row, ensure_ascii=False, sort_keys=True)
                     for row in rows) + chr(10), encoding='utf-8',
        newline=chr(10))
    summary = binding_stage.summarize(rows)
    summary['differences_by_kind'] = binding_stage.classify(rows)
    summary['source'] = payload.get('source')
    pathlib.Path(out_path).with_suffix('.summary.json').write_text(
        json.dumps({'schema': 'second-impl-binding-compare-v1', **summary},
                   ensure_ascii=False, sort_keys=True, indent=1) + chr(10),
        encoding='utf-8', newline=chr(10))
    print(json.dumps({k: summary[k] for k in
                      ('functions_compared', 'params_agree',
                       'params_independent', 'params_production',
                       'vararg_functions', 'statuses',
                       'differences_by_kind')}, ensure_ascii=False))
    return 0 if summary['params_agree'] == summary['functions_compared'] and         not [k for k in summary['statuses'] if k.startswith('function_missing')]         else 1


def binding_negatives(extract_path, out_path):
    """形参切片负控制。"""
    from script_model.wire import closure_v2

    from . import binding_stage
    payload = json.loads(pathlib.Path(extract_path).read_text('utf-8'))
    cases = {}
    for path in sorted(payload['facts'])[:3]:
        for name, case in binding_stage.run_negatives(
                path, payload['facts'][path]['functions'],
                closure_v2.doc(path)).items():
            cases[f'{name}@{path}'] = case
    out = {'schema': 'second-impl-binding-negatives-v1',
           'source': {'zip_sha256': _sha(ZIP)}, 'cases': cases}
    pathlib.Path(out_path).write_text(
        json.dumps(out, ensure_ascii=False, sort_keys=True, indent=1) + chr(10),
        encoding='utf-8', newline=chr(10))
    print(json.dumps({k: v['detected'] for k, v in cases.items()}))
    return 0 if all(v['detected'] or v.get('status') == 'no_fixture'
                    for v in cases.values()) else 1


def endpoints_compare(extract_path, out_path):
    """终点对账：源码实际终点 vs 冻结合同登记表。"""
    from . import endpoints_stage
    payload = json.loads(pathlib.Path(extract_path).read_text('utf-8'))
    result = endpoints_stage.summarize(payload['facts'], None)
    pathlib.Path(out_path).write_text(
        json.dumps({'schema': 'second-impl-endpoints-compare-v1',
                    'source': payload.get('source'), **result},
                   ensure_ascii=False, sort_keys=True, indent=1) + chr(10),
        encoding='utf-8', newline=chr(10))
    print(json.dumps({k: result[k] for k in
                      ('sites_total', 'distinct_endpoints',
                       'sites_in_contract', 'sites_out_of_contract',
                       'distinct_out_of_contract', 'contract_entries')},
                     ensure_ascii=False))
    return 0


def endpoints_negatives(extract_path, out_path):
    """终点切片负控制：合同内终点改名要判出合同外；合同条目改坏要掉出合同。"""
    from . import endpoints_stage
    payload = json.loads(pathlib.Path(extract_path).read_text('utf-8'))
    engine, libs, _entries = endpoints_stage.contract_endpoints()
    totals = {}
    for data in payload['facts'].values():
        for endpoint, count in data.items():
            totals[endpoint] = totals.get(endpoint, 0) + count
    sample = next((name for name in totals
                   if endpoints_stage.in_contract(name, engine, libs)), None)
    if sample is None:
        raise SystemExit('no in-contract endpoint in extract; cannot control')
    cases = endpoints_stage.run_negatives(sample)
    out = {'schema': 'second-impl-endpoints-negatives-v1',
           'source': {'zip_sha256': _sha(ZIP), 'sample_endpoint': sample},
           'cases': cases}
    pathlib.Path(out_path).write_text(
        json.dumps(out, ensure_ascii=False, sort_keys=True, indent=1) + chr(10),
        encoding='utf-8', newline=chr(10))
    print(json.dumps({k: v['detected'] for k, v in cases.items()}))
    return 0 if all(v['detected'] for v in cases.values()) else 1


def records_check(delivery_dir, out_path):
    """记录可追溯性检查：逐记录核对指针、语句构造、源身份与行号范围。"""
    import zipfile

    from script_model.wire import closure_v2

    from . import records_stage
    root = pathlib.Path(delivery_dir)
    rows = []
    coverage = {}
    with zipfile.ZipFile(ZIP) as archive:
        for record_file in sorted((root / 'records').glob('*.jsonl')):
            slug = record_file.name[: -len('.jsonl')]
            path = 'script/' + slug
            src = archive.read(path).decode('utf-8')
            records = [json.loads(line) for line in
                       record_file.read_text('utf-8').splitlines()]
            doc_for = lambda dep_path: closure_v2.doc(dep_path)
            script_rows, shapes = records_stage.check_script_with_deps(
                path, src, records, closure_v2.doc(path), doc_for)
            rows.extend(script_rows)
            coverage[path] = records_stage.statement_coverage(shapes,
                                                               script_rows)
    summary = records_stage.summarize(rows)
    summary['by_obligation'] = records_stage.by_obligation(rows)
    summary['deps'] = records_stage.summarize_deps(rows)
    summary['statement_coverage'] = {
        'statements': sum(v['statements'] for v in coverage.values()),
        'statements_with_records': sum(v['statements_with_records']
                                       for v in coverage.values())}
    pathlib.Path(out_path).write_text(
        chr(10).join(json.dumps(row, ensure_ascii=False, sort_keys=True)
                     for row in rows) + chr(10), encoding='utf-8',
        newline=chr(10))
    pathlib.Path(out_path).with_suffix('.summary.json').write_text(
        json.dumps({'schema': 'second-impl-records-v1', **summary},
                   ensure_ascii=False, sort_keys=True, indent=1) + chr(10),
        encoding='utf-8', newline=chr(10))
    print(json.dumps({k: summary[k] for k in
                      ('records', 'statuses', 'sha_matches',
                       'span_in_range', 'construct_agrees',
                       'statement_coverage')}, ensure_ascii=False))
    return 0 if summary['statuses'].get('checked', 0) == summary['records']         else 1


def records_negatives(delivery_dir, out_path):
    """记录切片负控制（含一项「必须不误报」的反向控制）。"""
    import zipfile

    from script_model.wire import closure_v2

    from . import records_stage
    root = pathlib.Path(delivery_dir)
    cases = {}
    wanted = {'source_shape_shift', 'break_pointer', 'wrong_sha',
              'swap_statement_undetectable'}
    with zipfile.ZipFile(ZIP) as archive:
        for record_file in sorted((root / 'records').glob('*.jsonl'))[:3]:
            path = 'script/' + record_file.name[: -len('.jsonl')]
            records = [json.loads(line) for line in
                       record_file.read_text('utf-8').splitlines()]
            src = archive.read(path).decode('utf-8')
            for name, case in records_stage.run_negatives(
                    path, src, records, closure_v2.doc(path)).items():
                if name in wanted:
                    cases[f'{name}@{path}'] = case
    out = {'schema': 'second-impl-records-negatives-v1',
           'source': {'zip_sha256': _sha(ZIP)}, 'cases': cases}
    pathlib.Path(out_path).write_text(
        json.dumps(out, ensure_ascii=False, sort_keys=True, indent=1) + chr(10),
        encoding='utf-8', newline=chr(10))
    print(json.dumps({k: v['detected'] for k, v in cases.items()}))
    return 0 if all(v['detected'] or v.get('status') == 'no_fixture' or
                    v['expected'] == 'not_detectable_by_traceability'
                    for v in cases.values()) else 1


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv:
        print(__doc__)
        return 2
    if argv[0] == 'compare':
        return compare(argv[1], argv[2])
    if argv[0] == 'negatives':
        return negatives(argv[1] if len(argv) > 1 else 'slice-negatives.json')
    if argv[0] == 'factory-compare':
        return factory_compare(argv[1], argv[2])
    if argv[0] == 'review-compare':
        return review_compare(argv[1], argv[2])
    if argv[0] == 'review-negatives':
        return review_negatives(argv[1] if len(argv) > 1 else
                                'review-negatives.json')
    if argv[0] == 'records-check':
        return records_check(argv[1], argv[2])
    if argv[0] == 'records-negatives':
        return records_negatives(argv[1], argv[2])
    if argv[0] == 'endpoints-compare':
        return endpoints_compare(argv[1], argv[2])
    if argv[0] == 'endpoints-negatives':
        return endpoints_negatives(argv[1], argv[2])
    if argv[0] == 'binding-compare':
        return binding_compare(argv[1], argv[2])
    if argv[0] == 'binding-negatives':
        return binding_negatives(argv[1], argv[2])
    if argv[0] == 'literals-compare':
        return literals_compare(argv[1], argv[2])
    if argv[0] == 'literals-negatives':
        return literals_negatives(argv[1], argv[2])
    if argv[0] == 'top-shapes-compare':
        return top_shapes_compare(argv[1], argv[2])
    if argv[0] == 'registrations-compare':
        return registrations_compare(argv[1], argv[2])
    if argv[0] == 'registrations-negatives':
        return registrations_negatives(argv[1], argv[2])
    if argv[0] == 'exprs-compare':
        return exprs_compare(argv[1], argv[2])
    if argv[0] == 'exprs-negatives':
        return exprs_negatives(argv[1], argv[2])
    if argv[0] == 'shapes-compare':
        return shapes_compare(argv[1], argv[2])
    if argv[0] == 'shapes-negatives':
        return shapes_negatives(argv[1], argv[2])
    if argv[0] == 'effects-compare':
        return effects_compare(argv[1], argv[2])
    if argv[0] == 'effects-negatives':
        return effects_negatives(argv[1] if len(argv) > 1 else
                                 'effects-negatives.json')
    if argv[0] == 'factory-negatives':
        return factory_negatives(argv[1] if len(argv) > 1 else
                                 'factory-negatives.json')
    print(f'unknown command {argv[0]}')
    return 2


if __name__ == '__main__':
    sys.exit(main())
