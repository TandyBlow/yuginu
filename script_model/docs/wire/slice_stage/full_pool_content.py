# -*- coding: utf-8 -*-
"""full_pool_content — 把逐记录内容对账从校准集扩到交付里的每一个脚本。

对账逻辑全部来自既有切片模块（结构/装配/身份/依赖/角色/注册/触发/动作），本模块只做
三件事：**每个脚本只解析一次源码**、**按义务分派到对应检查器**、**把逐脚本结果固化成
可复跑、可对比的文件**：

- `per_script.jsonl`：一行一个脚本（记录数、一致数、未判数、按义务的计数），
- `diffs.jsonl`：只写「非一致」与「未判」的明细，便于逐条查，
- `summary.json`：总量、按义务、按状态的合计（不含计时，保证双跑逐字节相同），
- `progress.json`：只在跑的过程中更新（含用时），不参与复跑对比。

判据只读源码独立解析 + 交付里的记录字段；不读生产别的产物。
"""
import collections
import hashlib
import json
import pathlib
import time
import zipfile

from second_impl import lua_parse_stmt

from . import (records_alias, records_attr, records_content, records_domain,
               records_fidelity, records_reg, records_repr, records_role,
               records_trigger, source_obligations)

ZIP_PATH = 'D:/software/MDPro3/Data/script.zip'
ZIP_SHA = ('daeb84794eb19d3191d24ae657e980445f76fa823cb07b2855a15c04214b39ef')

ROLE_METHODS = records_role.ROLE_METHODS

# 状态三类：一致 / 如实未判 / 有差异。未判不是「一致」，也不算差异。
# 「未判」= 受检字段没被证明，也没被推翻。任何**不能从源码闭合**的状态都在这里，
# 否则会被算进「差异」，把诚实未判说成实现错误。
UNJUDGED_STATUSES = ('chain_located_rule_unchecked', 'rule_unchecked',
                     'effect_type_unchecked', 'endpoint_not_in_contract',
                     'receiver_grounded_only', 'endpoint_only',
                     'args_unverified', 'recv_kind_unchecked',
                     'receiver_unbound', 'ambiguous_call',
                     'chain_head_not_binding', 'not_statement_scoped')


def _slug(path):
    return path.replace('script/', '').replace('/', '__')


def zip_digest():
    digest = hashlib.sha256()
    with open(ZIP_PATH, 'rb') as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest()


def load_view(src):
    """一个脚本只解析一次，派生各检查器要的索引。"""
    nodes = lua_parse_stmt.parse(src)
    functions = {}
    top = []
    for node in nodes:
        kind = node.get('kind')
        if kind in ('function_def', 'local_function'):
            name = node.get('name')
            if name:
                functions[name] = node
            continue
        if kind == 'assign':
            values = node.get('values') or []
            if len(values) == 1 and values[0].get('kind') in ('function',
                                                              'function_def'):
                target = (node.get('targets') or [{}])[0]
                name = target.get('name') \
                    if target.get('kind') == 'name' \
                    else (target.get('text') or '')
                if name:
                    functions[name] = values[0]
                # 仍算顶层语句：生产的 top_body 保留函数赋值形式（序号依赖它）
                top.append(node)
                continue
        top.append(node)
    statements = {}
    for name, node in functions.items():
        for index, statement in enumerate(node.get('body') or []):
            statements[(name, index)] = statement
    return {'functions': functions, 'top': top, 'statements': statements,
            'index': {'functions': functions, 'top': top,
                      'statements': statements}}


def check_script(path, records, view, names, sources, funcs_cache,
                 returns=None):
    """按义务分派到对应检查器，返回逐记录结果。"""
    rows = []
    by_id = {record['id']: record for record in records}
    for record in records:
        obligation = record.get('obligation')
        kinds = [rep.get('kind')
                 for rep in record.get('representations') or []]
        if 'domain_call_slot' in kinds:
            row = records_domain.check_record(path, record, view['index'])
        elif obligation == 'O-REPR-STRUCT':
            row = records_repr.check_record(path, record,
                                            view['statements'], view['top'])
        elif obligation == 'O-DECL-ATTR':
            row = records_attr.check_decl_attr(path, record,
                                               view['statements'])
        elif obligation == 'O-IDENT':
            rule = ((record.get('representations') or [{}])[0]
                    .get('payload') or {}).get('rule_id')
            alias_rules = ('IR-ALIAS', 'IR-LOCAL-QUERY', 'IR-CHAIN-RECV',
                           'IR-LIB-NS', 'IR-LIB-TABLE')
            if rule in alias_rules and returns is not None:
                row = records_alias.check_alias(path, record,
                                                view['statements'], view['top'],
                                                view['functions'], returns)
            else:
                row = records_attr.check_ident(path, record,
                                               view['statements'], view['top'],
                                               view['functions'])
        elif obligation == 'O-DEP':
            row = records_content.check_record(path, record, view['index'],
                                               names)
        elif obligation in ROLE_METHODS:
            row = records_role.check_role(path, record, view['index'], sources,
                                          funcs_cache)
        elif obligation == 'O-REG':
            row = records_reg.check_registration(path, record, view['index'],
                                                 by_id)
        elif obligation == 'O-TRIGGER':
            row = records_trigger.check_trigger(path, record,
                                                view['index'])
        elif obligation == 'O-ACTION':
            row = records_reg.check_action(path, record, view['index'], names)
        elif obligation == 'O-FIDELITY':
            row = records_fidelity.check_record(path, record)
        else:
            row = {'path': path, 'id': record.get('id'),
                   'obligation': obligation, 'status': 'no_checker'}
        row.setdefault('obligation', obligation)
        rows.append(row)
    return rows


def _source_loader(archive, limit=256):
    """有界源码缓存：逐脚本用完即走，避免 13k 份源码常驻内存。"""
    cache = collections.OrderedDict()

    def load(path):
        if path in cache:
            cache.move_to_end(path)
            return cache[path]
        try:
            value = archive.read(path).decode('utf-8')
        except KeyError:
            value = None
        cache[path] = value
        if len(cache) > limit:
            cache.popitem(last=False)
        return value

    return load


def run(delivery_dir, out_dir, wanted=None, heartbeat=10.0, limit=None,
        verify_input=True, coverage=True):
    if verify_input:
        actual = zip_digest()
        if actual != ZIP_SHA:
            raise SystemExit(f'script.zip sha256 {actual} != fixed {ZIP_SHA}')
    delivery = pathlib.Path(delivery_dir)
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    names = records_content.primitive_names()
    returns = records_alias.primitive_returns()
    funcs_cache = {}
    started = time.monotonic()
    last_report = started
    totals = {'scripts': 0, 'records': 0, 'agrees': 0, 'unjudged': 0,
              'differs': 0}
    statuses = {}
    by_obligation = {}
    coverage_totals = {}
    diffs_path = out / 'diffs.jsonl'
    coverage_path = out / 'coverage.jsonl'
    with zipfile.ZipFile(ZIP_PATH) as archive, \
            (out / 'per_script.jsonl').open('w', encoding='utf-8',
                                            newline='\n') as per_script, \
            diffs_path.open('w', encoding='utf-8', newline=chr(10)) as diffs, \
            coverage_path.open('w', encoding='utf-8', newline=chr(10)) as cov_out:
        sources = _source_loader(archive)
        manifest = (delivery / 'manifest.jsonl').read_text('utf-8').splitlines()
        wanted_set = set(wanted) if wanted else None
        for line in manifest:
            entry = json.loads(line)
            path = entry['path']
            if wanted_set is not None and path not in wanted_set:
                continue
            record_file = delivery / 'records' / f'{_slug(path)}.jsonl'
            records = [json.loads(text) for text in
                       record_file.read_text('utf-8').splitlines()]
            view = load_view(archive.read(path).decode('utf-8'))
            rows = check_script(path, records, view, names, sources,
                                funcs_cache, returns)
            counts = {}
            for row in rows:
                status = row['status']
                counts[status] = counts.get(status, 0) + 1
                statuses[status] = statuses.get(status, 0) + 1
                bucket = by_obligation.setdefault(row['obligation'], {})
                bucket[status] = bucket.get(status, 0) + 1
                if status != 'agrees':
                    diffs.write(json.dumps(row, ensure_ascii=False,
                                           sort_keys=True) + '\n')
            if coverage:
                cov = source_obligations.coverage(records,
                                                  source_obligations.enumerate_sites(view),
                                                  names)
                cov_out.write(json.dumps({'path': path, 'by_obligation': cov},
                                         ensure_ascii=False, sort_keys=True)
                              + chr(10))
                for family, entry in cov.items():
                    acc = coverage_totals.setdefault(
                        family, {'sites': 0, 'recorded': 0,
                                 'unrecorded_sites': 0,
                                 'records_without_site': 0,
                                 'unrecorded_with_contract_endpoint': 0,
                                 'unrecorded_without_contract_endpoint': 0})
                    by_kind = acc.setdefault('unrecorded_by_kind', {})
                    for label, count in (entry.get('unrecorded_by_kind')
                                         or {}).items():
                        by_kind[label] = by_kind.get(label, 0) + count
                    for key in acc:
                        if key == 'unrecorded_by_kind':
                            continue
                        acc[key] += entry.get(key, 0)
            agrees = counts.get('agrees', 0)
            unjudged = sum(counts.get(status, 0)
                           for status in UNJUDGED_STATUSES)
            summary_row = {'path': path, 'records': len(rows),
                           'agrees': agrees, 'unjudged': unjudged,
                           'differs': len(rows) - agrees - unjudged,
                           'statuses': dict(sorted(counts.items()))}
            per_script.write(json.dumps(summary_row, ensure_ascii=False,
                                        sort_keys=True) + '\n')
            totals['scripts'] += 1
            totals['records'] += len(rows)
            totals['agrees'] += agrees
            totals['unjudged'] += summary_row['unjudged']
            totals['differs'] += summary_row['differs']
            if limit is not None and totals['scripts'] >= limit:
                break
            now = time.monotonic()
            if now - last_report >= heartbeat:
                last_report = now
                (out / 'progress.json').write_text(
                    json.dumps({'scripts': totals['scripts'],
                                'records': totals['records'],
                                'elapsed_s': round(now - started, 1)},
                               ensure_ascii=False, sort_keys=True),
                    encoding='utf-8')
                print(f'progress {totals["scripts"]} scripts '
                      f'{totals["records"]} records '
                      f'{round(now - started, 1)}s', flush=True)
    payload = {'schema': 'second-impl-full-pool-content-v1',
               'zip_sha256': ZIP_SHA, 'delivery': str(delivery_dir),
               'totals': totals,
               'statuses': dict(sorted(statuses.items())),
               'by_obligation': {key: dict(sorted(value.items()))
                                 for key, value in sorted(by_obligation.items())},
               'coverage': dict(sorted(coverage_totals.items())),
               'artifacts': {
                   'per_script_sha256': hashlib.sha256(
                       (out / 'per_script.jsonl').read_bytes()).hexdigest(),
                   'diffs_sha256': hashlib.sha256(diffs_path.read_bytes()).hexdigest(),
                   'coverage_sha256': hashlib.sha256(
                       coverage_path.read_bytes()).hexdigest() if coverage else None}}
    (out / 'summary.json').write_text(
        json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=1),
        encoding='utf-8')
    print(f'scripts={totals["scripts"]} records={totals["records"]} '
          f'agrees={totals["agrees"]} differs={totals["differs"]}', flush=True)
    return payload


if __name__ == '__main__':
    import sys
    delivery = sys.argv[1] if len(sys.argv) > 1 else \
        'script_model/_out/calib_delivery'
    target = sys.argv[2] if len(sys.argv) > 2 else \
        '.git/pi-semantic-goal/runs/full_pool_content'
    run(delivery, target)
