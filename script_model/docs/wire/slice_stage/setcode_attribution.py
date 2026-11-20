# -*- coding: utf-8 -*-
"""setcode_attribution — 码在码册里、却没有对应触发记录的位点，按原因分组。

判据只看源码与冻结合同：

- 源码里 `SetCode(C)` 所在的效果变量，在**同一次绑定**内（最近一次
  `Effect.CreateEffect`/`Clone` 之后、下一次重新绑定之前）有没有 `SetType`；
- `SetType` 的类型串是单一类型还是 `A+B` 组合；
- `(类型串, C)` 是否在码册里；`C` 本身是否在码册里。

由此把「码在册但无记录」分成：同绑定内找不到类型 / 类型是组合串 / 类型是单一值但
码册没有这个组合。输出只用于裁定码册范围（Q7），不改合同、不改生产。
"""
import json
import pathlib
import zipfile

from . import full_pool_content as fpc
from . import records_content
from . import source_obligations

CONTRACT = pathlib.Path(__file__).resolve().parents[1] / 'closure_contract'


def roster():
    data = json.loads((CONTRACT / 'criteria.json').read_text('utf-8'))
    pairs = {(entry.get('effect_type'), entry.get('code'))
             for entry in data.get('code_roster', [])}
    codes = {entry.get('code') for entry in data.get('code_roster', [])}
    return pairs, codes


def _const_names(node):
    """取表达式里的常量名列表（`A+B` 会得到 [A,B]）。"""
    if not isinstance(node, dict):
        return []
    kind = node.get('kind')
    if kind in ('name', 'field'):
        return [node.get('text') or node.get('name')]
    if kind in ('binop', 'binary') and             (node.get('op') or node.get('operator')) == '+':
        return _const_names(node.get('lhs')) + _const_names(node.get('rhs'))
    return []


def _walk(statement, root):
    """深度优先产出 (语句, 顶层语句序号)；嵌套块按书写顺序展开。"""
    if not isinstance(statement, dict):
        return
    yield statement, root
    def _body(node):
        if isinstance(node, dict):
            return node.get('body') or []
        return node if isinstance(node, list) else []

    for branch in statement.get('branches') or []:
        for inner in _body(branch.get('body') if isinstance(branch, dict)
                           else None):
            yield from _walk(inner, root)
    orelse = statement.get('orelse')
    if orelse is not None:
        for inner in _body(orelse.get('body') if isinstance(orelse, dict)
                           else orelse):
            yield from _walk(inner, root)
    if 'branches' not in statement:
        for inner in _body(statement.get('body')):
            yield from _walk(inner, root)


def _all_statements(view, function_name):
    """→ [(位置, 顶层序号, 语句)]，位置＝深度优先序号（等于源码书写顺序）。"""
    roots = []
    for (name, index), statement in view['statements'].items():
        if name == function_name:
            roots.append((index, statement))
    out = []
    position = 0
    for index, statement in sorted(roots, key=lambda item: item[0]):
        for node, root in _walk(statement, index):
            out.append((position, root, node))
            position += 1
    return out


BLOCK_KEYS = ('branches', 'body', 'orelse')


def _direct_calls(statement):
    """只看这条语句自身的表达式，不进嵌套语句块（块里的语句会被单独遍历）。"""
    found = []

    def walk(node):
        if isinstance(node, list):
            for item in node:
                walk(item)
            return
        if not isinstance(node, dict):
            return
        if node.get('kind') in ('call', 'invoke'):
            found.append(node)
        for key, value in node.items():
            if key in BLOCK_KEYS:
                continue
            if isinstance(value, (dict, list)):
                walk(value)

    walk({key: value for key, value in statement.items()
          if key not in BLOCK_KEYS})
    return found


def _method(node):
    """被调名：兼容 `callee` 包装与 invoke 节点自身带 `method` 两种形状。"""
    if not isinstance(node, dict):
        return None, None
    callee = node.get('callee') or {}
    name = callee.get('name') or node.get('method')
    obj = callee.get('obj') or node.get('obj') or {}
    return name, obj.get('name')


def _bindings(statements, var):
    """同绑定区间：该变量每次 `Effect.CreateEffect`/`Clone` 的位置。"""
    spans = []
    for position, _root, statement in statements:
        names = list(statement.get('names') or [])
        for target in statement.get('targets') or []:
            if isinstance(target, dict):
                names.append(target.get('id') or target.get('name'))
        if var not in names:
            continue
        for value in statement.get('values') or []:
            if isinstance(value, dict):
                name, _receiver = _method(value)
                if name in ('CreateEffect', 'Clone'):
                    spans.append(position)
                    break
    return sorted(spans)


def _same_binding(spans, position):
    found = [span for span in spans if span <= position]
    return found[-1] if found else None


def classify_script(path, records, view, pairs, codes):
    """→ [(位点, 码, 类型串, 原因)]，只收录「码在册但无记录」的位点。"""
    sites = source_obligations.enumerate_sites(view)
    recorded = set()
    for record in records:
        if record.get('obligation') == 'O-TRIGGER':
            key = source_obligations._record_key(record)
            if key is not None:
                recorded.add(key)
    out = []
    functions = {}
    for name, _index in sites.get('O-TRIGGER', set()):
        if name not in functions:
            functions[name] = _all_statements(view, name)
    for name, index in sorted(sites.get('O-TRIGGER', set())):
        if (name, index) in recorded:
            continue
        statements = functions[name]
        for position, root, statement in statements:
            if root != index:
                continue
            code = None
            var = None
            for call in _direct_calls(statement):
                endpoint = records_content._call_endpoint(call)
                if endpoint and endpoint.split('.')[-1] == 'SetCode':
                    first = (call.get('args') or [None])[0]
                    if isinstance(first, dict):
                        code = first.get('text') or first.get('name')
                    var = _method(call)[1]
                    break
            if not code or code not in codes:
                continue
            spans = _bindings(statements, var) if var else []
            bound = _same_binding(spans, position)
            types = []
            for other_position, _other_root, other in statements:
                if bound is not None and other_position < bound:
                    continue
                if _same_binding(spans, other_position) != bound:
                    continue
                for call in _direct_calls(other):
                    endpoint = records_content._call_endpoint(call)
                    if endpoint and endpoint.split('.')[-1] == 'SetType'                             and _method(call)[1] == var:
                        args = call.get('args') or []
                        names = _const_names(args[0]) if args else []
                        if names:
                            types.append('+'.join(names))
            if not types:
                reason = 'no_settype_in_binding'
                type_name = None
            else:
                type_name = types[0]
                if any('+' in value for value in types):
                    reason = 'composite_type_not_in_roster'
                    type_name = next(value for value in types if '+' in value)
                elif (type_name, code) in pairs:
                    reason = 'pair_present_but_unrecorded'
                else:
                    reason = 'roster_lacks_pair'
            out.append({'path': path, 'site': f'{name}#{index}', 'code': code,
                        'type': type_name, 'reason': reason})
    return out


def run(delivery, out_dir, limit=None, heartbeat=10.0):
    import time

    pairs, codes = roster()
    root = pathlib.Path(delivery)
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    files = sorted((root / 'records').glob('*.jsonl'))
    if limit:
        files = files[:limit]
    cases = []
    archive = zipfile.ZipFile(fpc.ZIP_PATH)
    started = time.monotonic()
    last = started
    for done, item in enumerate(files, 1):
        path = 'script/' + item.name[:-len('.jsonl')]
        records = [json.loads(line) for line in
                   item.read_text(encoding='utf-8').splitlines()]
        view = fpc.load_view(archive.read(path).decode('utf-8'))
        cases.extend(classify_script(path, records, view, pairs, codes))
        now = time.monotonic()
        if now - last >= heartbeat or done == 1:
            print(f'progress {done}/{len(files)} scripts {round(now - started, 1)}s',
                  flush=True)
            last = now
    counts = {}
    samples = {}
    for case in cases:
        counts[case['reason']] = counts.get(case['reason'], 0) + 1
        samples.setdefault(case['reason'], []).append(case)
    summary = {'scripts': len(files), 'cases': len(cases),
               'reasons': dict(sorted(counts.items())),
               'samples': {reason: items[:5]
                           for reason, items in sorted(samples.items())},
               'by_code': {}}
    for case in cases:
        entry = summary['by_code'].setdefault(case['code'], {})
        entry[case['reason']] = entry.get(case['reason'], 0) + 1
    (out / 'setcode.json').write_text(
        json.dumps(summary, ensure_ascii=False, sort_keys=True, indent=1) + '\n',
        encoding='utf-8', newline='\n')
    print(json.dumps(summary['reasons'], ensure_ascii=False))
    return summary


if __name__ == '__main__':
    import sys

    delivery = sys.argv[1] if len(sys.argv) > 1 else \
        'script_model/_out/pool_delivery_full2'
    out_dir = sys.argv[2] if len(sys.argv) > 2 else \
        '.git/pi-semantic-goal/runs/setcode'
    run(delivery, out_dir)
