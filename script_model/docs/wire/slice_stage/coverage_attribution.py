# -*- coding: utf-8 -*-
"""coverage_attribution — 未记录源码位点按语法形态分桶（诊断，不改判据）。

输入：全池交付（records/*.jsonl）+ 固定 script.zip。
对每个义务，把「源码里有位点、交付里没有对应记录」的位点按可复核的形态分组：

- `O-DEP`：语句里的调用终点落在冻结合同内外的情况、接收者名；
- `O-TRIGGER`：`SetCode` 的常量名是否在码册里出现过（区分「码册没有这个码」与「类型不匹配」）；
- 角色六义务：语句形态（`call_stmt`/`local`/`return`…）与装配方法；
- 效果创建：语句形态。

每桶给出计数与最多 3 个样例位点。输出只用于决定下一步查什么，不写进合同产物。
"""
import hashlib
import json
import pathlib
import sys
import time
import zipfile

from second_impl import lua_parse_stmt

from . import full_pool_content as fpc
from . import records_content
from . import source_obligations

ZIP_SHA = 'daeb84794eb19d3191d24ae657e980445f76fa823cb07b2855a15c04214b39ef'
ROLE_FAMILIES = source_obligations.ROLE_FAMILIES


def _roster_codes():
    root = pathlib.Path(__file__).resolve().parents[1]
    contract = json.loads((root / 'closure_contract/criteria.json')
                          .read_text(encoding='utf-8'))
    pairs = {(entry.get('effect_type'), entry.get('code'))
             for entry in contract.get('code_roster', [])}
    codes = {entry.get('code') for entry in contract.get('code_roster', [])}
    return pairs, codes


def _first_const(statement, method):
    """语句里某个方法的第一个常量实参名（用于 SetCode 的码名）。"""
    found = []

    def walk(node):
        if isinstance(node, list):
            for item in node:
                walk(item)
            return
        if not isinstance(node, dict):
            return
        if node.get('method') == method:
            args = node.get('args') or []
            if args and isinstance(args[0], dict):
                found.append(args[0].get('name'))
        for value in node.values():
            if isinstance(value, (dict, list)):
                walk(value)

    walk(statement)
    return found[0] if found else None


def _dep_descriptor(statement, endpoints, contract_names):
    inside = [name for name in endpoints if name in contract_names]
    outside = [name for name in endpoints if name not in contract_names]
    if inside and outside:
        shape = 'mixed'
    elif inside:
        shape = 'contract_only'
    else:
        shape = 'outside_only'
    return {'shape': shape,
            'receivers': sorted({name.split('.')[0] for name in inside}),
            'methods': sorted({name.split('.')[-1] for name in inside}),
            'outside_receivers': sorted({name.split('.')[0] for name in outside}),
            'endpoints': sorted(set(inside))[:6]}


def _handler_state(view, statement):
    """角色装配的实参是不是本文件里能解析到的函数引用（诊断用）。"""
    found = []

    def walk(node):
        if isinstance(node, list):
            for item in node:
                walk(item)
            return
        if not isinstance(node, dict):
            return
        if node.get('kind') in ('call', 'invoke'):
            args = node.get('args') or []
            if args and isinstance(args[0], dict):
                found.append(args[0])
        for value in node.values():
            if isinstance(value, (dict, list)):
                walk(value)

    walk(statement)
    if not found:
        return 'no_arg'
    first = found[0]
    kind = first.get('kind')
    text = first.get('text') or first.get('name') or ''
    if kind == 'name':
        return 'local_reference' if text in view['functions']             else 'missing_definition'
    if kind == 'field':
        head = text.split('.')[0]
        if head in ('aux', 'Auxiliary'):
            return 'namespace_reference'
        return 'qualified_reference'
    if kind == 'invoke':
        return 'call_expression'
    if kind == 'function':
        return 'inline_closure'
    if kind in ('number', 'string', 'boolean', 'nil'):
        return 'literal'
    return 'other_expression'


def _first_call_arg(statement):
    for call in source_obligations._calls(statement):
        args = call.get('args') or []
        if args and isinstance(args[0], dict):
            return args[0]
    return None


def _nearest_settype(view, fn_name, index, statement):
    """同一函数里、在该语句之前最近的一条 `SetType` 常量（源码顺序，诊断用）。"""
    line = statement.get('line') or 0
    best = None
    for (other_fn, other_index), other in view['statements'].items():
        if other_fn != fn_name:
            continue
        other_line = other.get('line') or 0
        if other_line > line or other_index == index:
            continue
        for call in source_obligations._calls(other):
            endpoint = records_content._call_endpoint(call)
            if endpoint and endpoint.split('.')[-1] == 'SetType':
                value = _first_const(other, 'SetType')
                if value and (best is None or other_line >= best[0]):
                    best = (other_line, value)
    return best[1] if best else None


def _created_names(statement):
    names = list(statement.get('names') or [])
    for target in statement.get('targets') or []:
        if isinstance(target, dict):
            names.append(target.get('id') or target.get('name'))
    return [name for name in names if isinstance(name, str)]


def _used_later(view, fn_name, index, statement):
    """创建后的效果变量在后面是否被当作接收者使用（用来区分「死效果」）。"""
    names = set(_created_names(statement))
    if not names:
        return 'no_local'
    for (other_fn, other_index), other in view['statements'].items():
        if other_fn != fn_name or other_index <= index:
            continue
        for call in source_obligations._calls(other):
            obj = (call.get('callee') or {}).get('obj') or {}
            if obj.get('kind') == 'name' and obj.get('name') in names:
                return 'yes'
    return 'no'


def _bump(buckets, key, sample):
    entry = buckets.setdefault(key, {'count': 0, 'samples': []})
    entry['count'] += 1
    if len(entry['samples']) < 3:
        entry['samples'].append(sample)


def attribute_script(path, records, view, names, roster):
    pairs, codes = roster
    contract_names = set(names.values())
    sites = source_obligations.enumerate_sites(view)
    by_obligation = {}
    for record in records:
        obligation = record.get('obligation')
        key = (source_obligations._identity_creation_key(record)
               if obligation == 'O-IDENT'
               else source_obligations._record_key(record))
        if key is not None:
            by_obligation.setdefault(obligation, set()).add(key)
    out = {}
    for family, family_sites in sites.items():
        if family.startswith('_'):
            continue
        uncovered = sorted(family_sites - by_obligation.get(family, set()))
        if not uncovered:
            continue
        buckets = {}
        for name, index in uncovered:
            statement = view['statements'].get((name, index)) or {}
            kind = statement.get('kind')
            sample = f'{path}#/functions/{name}/body/body/{index}'
            if family == 'O-DEP':
                labels = sites.get('_dep_covered', {}).get((name, index)) or []
                key = 'covered=' + ','.join(labels or ['dependency_read'])
                _bump(buckets, key, sample)
                continue
            if family.startswith('O-DEP@'):
                endpoints = sites.get('_dep_endpoints', {}).get((name, index), [])
                desc = _dep_descriptor(statement, endpoints, contract_names)
                key = (f"{desc['shape']}|{kind}|"
                       f"{','.join(desc['receivers']) or '-'}|"
                       f"{','.join(desc['methods']) or '-'}")
                _bump(buckets, key, sample)
            elif family == 'O-TRIGGER':
                code = _first_const(statement, 'SetCode')
                effect_type = _nearest_settype(view, name, index, statement)
                pair = (effect_type, code) in pairs
                _bump(buckets, f'code={code}|roster={code in codes}'
                               f'|pair={pair}|type={effect_type}', sample)
            elif family == 'O-IDENT':
                _bump(buckets, f'kind={kind}|used_later='
                               f'{_used_later(view, name, index, statement)}',
                      sample)
            else:
                method = next((meth for meth, fam in ROLE_FAMILIES.items()
                               if fam == family), '?')
                if method in source_obligations.HANDLER_METHODS:
                    _bump(buckets, f'method={method}|kind={kind}|'
                                   f'handler={_handler_state(view, statement)}',
                          sample)
                else:
                    arg = _first_call_arg(statement)
                    _bump(buckets, f'method={method}|kind={kind}'
                                   f'|arg={arg.get("kind") if arg else None}',
                          sample)
        out[family] = {'unrecorded': len(uncovered), 'buckets': buckets}
    return out


def run(delivery, out_dir, limit=None, heartbeat=10.0):
    root = pathlib.Path(delivery)
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    names = records_content.primitive_names()
    roster = _roster_codes()
    files = sorted((root / 'records').glob('*.jsonl'))
    if limit:
        files = files[:limit]
    totals = {}
    per_script = {}
    started = time.monotonic()
    last = started
    digest = hashlib.sha256()
    zf = zipfile.ZipFile('D:/software/MDPro3/Data/script.zip')
    check = hashlib.sha256(pathlib.Path('D:/software/MDPro3/Data/script.zip')
                           .read_bytes()).hexdigest()
    if check != ZIP_SHA:
        raise SystemExit('fixed input drift: script.zip sha256 mismatch')
    for done, item in enumerate(files, 1):
        path = 'script/' + item.name[:-len('.jsonl')]
        records = [json.loads(line) for line in
                   item.read_text(encoding='utf-8').splitlines()]
        view = fpc.load_view(zf.read(path).decode('utf-8'))
        result = attribute_script(path, records, view, names, roster)
        per_script[path] = result
        for family, entry in result.items():
            acc = totals.setdefault(family, {'unrecorded': 0, 'buckets': {}})
            acc['unrecorded'] += entry['unrecorded']
            for key, bucket in entry['buckets'].items():
                target = acc['buckets'].setdefault(key,
                                                   {'count': 0, 'samples': []})
                target['count'] += bucket['count']
                for sample in bucket['samples']:
                    if len(target['samples']) < 3:
                        target['samples'].append(sample)
        digest.update(json.dumps({path: result}, ensure_ascii=False,
                                 sort_keys=True).encode('utf-8'))
        now = time.monotonic()
        if now - last >= heartbeat or done == 1:
            print(f'progress {done}/{len(files)} scripts '
                  f'{round(now - started, 1)}s', flush=True)
            (out / 'progress.json').write_text(
                json.dumps({'scripts': done, 'of': len(files)}, sort_keys=True),
                encoding='utf-8', newline='\n')
            last = now
    for family in ('O-TRIGGER',):
        entry = totals.get(family)
        if entry:
            present = 0
            for key, bucket in entry['buckets'].items():
                parts = dict(part.split('=', 1) for part in key.split('|')
                             if '=' in part)
                if parts.get('roster') == 'True':
                    present += bucket['count']
            entry['code_in_roster_but_unrecorded'] = present
            entry['code_absent_from_roster'] = entry['unrecorded'] - present
    summary = {'scripts': len(files),
               'per_script_sha256': digest.hexdigest(),
               'totals': {family: dict(
                                   {'unrecorded': entry['unrecorded']},
                                   **{key: entry[key] for key in
                                      ('code_in_roster_but_unrecorded',
                                       'code_absent_from_roster')
                                      if key in entry},
                                   buckets=sorted(
                                       entry['buckets'].items(),
                                       key=lambda kv: -kv[1]['count'])[:20])
                          for family, entry in sorted(totals.items())}}
    (out / 'attribution.json').write_text(
        json.dumps(summary, ensure_ascii=False, sort_keys=True, indent=1) + '\n',
        encoding='utf-8', newline='\n')
    for family, entry in summary['totals'].items():
        print(family, entry['unrecorded'])
    return summary


if __name__ == '__main__':
    delivery = sys.argv[1] if len(sys.argv) > 1 else \
        'script_model/_out/pool_delivery_full2'
    out_dir = sys.argv[2] if len(sys.argv) > 2 else \
        '.git/pi-semantic-goal/runs/attribution'
    limit = int(sys.argv[3]) if len(sys.argv) > 3 else None
    run(delivery, out_dir, limit=limit)
