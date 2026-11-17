# -*- coding: utf-8 -*-
"""correspondence_effects — 全池 `/effects/N` 账本行的源码对应核验。

每条 `EffectRecord` 行必须满足：
1. `source_candidates` 恰 1 个，且该指针是源码里真实的创建调用
   （`origin=create` → `Effect.CreateEffect`；`origin=clone` → `x:Clone()`）；
2. clone 的 `clone_of.id` == 源码 `Clone` 调用的接收者名；
3. 行 `span` == 该创建调用所在语句起始行。

反向只作观测：源码里未被任何效果行引用的创建调用，按「是否被 RegisterEffect 使用」
分类（未注册=死配置/helper；已注册=候选缺口）。
"""
import argparse
import collections
import hashlib
import json
import pathlib
import re
import zipfile

from . import correspondence_map

_PATH_RE = re.compile(rb'"path":\s*"([^"]+)"')
_MARK = b'"node_kind": "EffectRecord"'


def _file_sha(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest()


def _is_create(call):
    return (call and call.get('shape') == 'field_call'
            and call.get('receiver') == 'Effect'
            and call.get('method') == 'CreateEffect')


def _is_clone(call):
    return call and call.get('shape') == 'invoke' \
        and call.get('method') == 'Clone'


def _check_row(row, by_ptr, totals):
    candidates = row.get('source_candidates') or []
    if len(candidates) != 1:
        totals['C18_candidate_count'] += 1
        return
    call = by_ptr.get(candidates[0])
    origin = row.get('origin')
    expected = _is_create(call) if origin == 'create' else _is_clone(call)
    if origin not in ('create', 'clone'):
        totals['C18_origin'] += 1
        return
    if not expected:
        # 公共库返回效果等「非直接创建」：语义待裁定，如实未判
        totals['candidate_not_call' if call is None
               else 'creation_not_direct'] += 1
        totals['effects_unjudged'] += 1
        return
    if origin == 'clone':
        clone_of = (row.get('clone_of') or {}).get('id')
        if clone_of != call.get('receiver'):
            totals['C18_clone_of'] += 1
            return
    if row.get('span') != call.get('stmt_line'):
        totals['C18_span'] += 1
        return
    totals['effects_proven'] += 1


def _reverse(path, calls, locals_by_value, effect_ptrs, totals):
    for call in calls:
        if not (_is_create(call) or _is_clone(call)):
            continue
        if call['ptr'] in effect_ptrs:
            continue
        name = locals_by_value.get(call['ptr'])
        registered = bool(name) and any(
            other.get('method') == 'RegisterEffect'
            and other.get('function') == call['function']
            and other.get('args_texts')
            and other['args_texts'][0] == name
            for other in calls)
        tail = call['ptr'].split('/values/', 1)[-1]
        if '/body/' in tail:
            scope = 'closure'
        elif path.split('/')[-1] in ('procedure.lua', 'utility.lua',
                                     'constant.lua'):
            scope = 'library'
        else:
            scope = 'other'
        totals[('unreferenced_registered_' if registered
                else 'unreferenced_unregistered_') + scope] += 1


def run(zip_path, ledger_path, out_dir, limit=None, progress=None):
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    archive = zipfile.ZipFile(zip_path)
    from .correspondence_source import constant_names
    consts = constant_names(archive.read('script/constant.lua').decode(
        'utf-8', errors='replace'))
    totals = collections.Counter()
    samples = []
    state = {'path': None, 'rows': [], 'scripts': 0}

    def flush():
        path, rows = state['path'], state['rows']
        state['rows'] = []
        if path is None or (limit is not None and state['scripts'] >= limit):
            return
        state['scripts'] += 1
        try:
            raw = archive.read(path)
        except KeyError:
            totals['missing_source_script'] += 1
            return
        mapped = correspondence_map.map_tree(
            raw.decode('utf-8', errors='replace'), consts)
        by_ptr = {call['ptr']: call for call in mapped['calls']}
        locals_by_value = {item['value_ptr']: item['name']
                           for item in mapped['locals']
                           if item.get('value_ptr')}
        totals['scripts'] += 1
        effect_ptrs = set()
        for row in rows:
            effect_ptrs.update(row.get('source_candidates') or [])
            before = sum(value for name, value in totals.items()
                         if name.startswith('C18_'))
            _check_row(row, by_ptr, totals)
            after = sum(value for name, value in totals.items()
                        if name.startswith('C18_'))
            if after != before and len(samples) < 50:
                samples.append({'path': path, 'ptr': row.get('ptr')})
        totals['effect_rows'] += len(rows)
        _reverse(path, mapped['calls'], locals_by_value, effect_ptrs, totals)
        if progress and totals['scripts'] % 2000 == 0:
            progress(f"scripts {totals['scripts']}")

    digest = hashlib.sha256()
    lines = 0
    with open(ledger_path, 'rb') as stream:
        for raw in stream:
            digest.update(raw)
            lines += 1
            match = _PATH_RE.search(raw)
            if match is None:
                continue
            path = match.group(1).decode('utf-8')
            if path != state['path']:
                flush()
                state['path'] = path
            if _MARK in raw:
                state['rows'].append(json.loads(raw.decode('utf-8')))
    flush()
    payload = {'inputs': {'zip': str(zip_path), 'zip_sha256': _file_sha(zip_path),
                          'ledger': str(ledger_path),
                          'ledger_sha256': digest.hexdigest(),
                          'ledger_lines': lines},
               'totals': dict(sorted(totals.items())),
               'samples': samples}
    (out / 'summary.json').write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')
    return payload


def main(argv=None):
    parser = argparse.ArgumentParser(description='/effects/N 对应核验')
    parser.add_argument('--zip', default='D:/software/MDPro3/Data/script.zip')
    parser.add_argument('--ledger',
                        default='script_model/_out/completeness_final/'
                                'node_ledger.jsonl')
    parser.add_argument('--out', required=True)
    parser.add_argument('--limit', type=int, default=None)
    args = parser.parse_args(argv)
    summary = run(args.zip, args.ledger, args.out, args.limit, progress=print)
    print(json.dumps(summary['totals'], ensure_ascii=False, sort_keys=True))


if __name__ == '__main__':
    main()
