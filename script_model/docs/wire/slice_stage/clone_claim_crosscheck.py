# -*- coding: utf-8 -*-
"""clone_claim_crosscheck — 克隆创建位点：源码身份 vs 交付认领。

`Clone` 只是方法名。这个核验器回答一个可证伪的问题：

  「交付在那些**源码证不出是效果对象**的克隆位点上，有没有声称 Effect？」

判定分三步，每一步都用独立来源：

1. 位点：冻结总账里 `callee.method == "Clone"` 的行（每个克隆创建一行）；
2. 身份：独立 AST（`records_attr._is_effect_rhs`，自己解析的 Lua、自己的作用域表）
   → `proven` / `not_effect` / `unproven`；
3. 认领：交付记录里该位点上有没有 `O-REG`/`O-IDENT`，以及有没有**效果对象键**的
   `O-REG`（其 `creation.call_ptr` 等于该位点）；认领是否「声称 Effect」看记录的
   `recv_kind` 或 `rule_id == 'IR-LOCAL-CREATE'`。

输出四格与两个清单。`false_claims` 必须为 0；`proven_without_effect_record` 是缺口，
只报数不判错。
"""
import collections
import json
import pathlib
import sys
import zipfile

from . import full_pool_content as fpc
from . import records_attr as ra

ZIP = 'D:/software/MDPro3/Data/script.zip'


def clone_rows(paths=None):
    """→ {path: [(ptr, line)]}，取自冻结总账。"""
    from script_model.wire import closure_inputs

    wanted = set(paths) if paths else None
    out = collections.defaultdict(list)
    with open(closure_inputs.resolve_ledger(), encoding='utf-8') as stream:
        for line in stream:
            if '"Clone"' not in line:
                continue
            row = json.loads(line)
            if (row.get('callee') or {}).get('method') != 'Clone':
                continue
            if wanted is not None and row['path'] not in wanted:
                continue
            out[row['path']].append((row['ptr'], row.get('span')))
    return out


def verdicts_by_line(src):
    """独立 AST：行号 → 身份判定（同一行多次克隆时取最严的那个）。"""
    view = fpc.load_view(src)
    functions = view.get('functions') or {}
    found = {}
    rank = {'proven': 0, 'unproven': 1, 'not_effect': 2}

    def walk(node, function_node):
        if isinstance(node, dict):
            if node.get('kind') == 'invoke' and node.get('method') == 'Clone':
                line = node.get('line') or 0
                verdict = ra._is_effect_rhs(node, function_node, line)
                label = {True: 'proven', False: 'not_effect',
                         None: 'unproven'}[verdict]
                if line not in found or rank[label] > rank[found[line]]:
                    found[line] = label
            for value in node.values():
                walk(value, function_node)
        elif isinstance(node, list):
            for item in node:
                walk(item, function_node)

    for function_node in functions.values():
        walk(function_node, function_node)
    return found


def _record_index(record_file):
    ids = {}
    keyed = {}
    if not record_file.is_file():
        return ids, keyed
    for line in record_file.read_text('utf-8').splitlines():
        if not line:
            continue
        record = json.loads(line)
        payload = (record.get('representations') or [{}])[0].get('payload') or {}
        ids[record['id']] = (payload.get('recv_kind'), payload.get('rule_id'))
        if record.get('obligation') == 'O-REG':
            creation = (payload.get('creation') or {}).get('call_ptr')
            if creation:
                keyed.setdefault(creation, []).append(
                    payload.get('runtime_context') or {})
    return ids, keyed


def check_script(path, src, ledger_rows, delivery_records):
    ids, keyed = _record_index(delivery_records)
    labels = verdicts_by_line(src)
    rows = []
    for ptr, line in ledger_rows:
        label = labels.get(line)
        row = {'path': path, 'ptr': ptr, 'line': line, 'identity': label}
        if label is None:
            row['status'] = 'line_not_matched'
            rows.append(row)
            continue
        claimed = []
        for obligation in ('O-REG', 'O-IDENT'):
            record_id = f'{path}#{ptr}#{obligation}'
            if record_id in ids:
                recv_kind, rule = ids[record_id]
                claimed.append({'obligation': obligation,
                                'recv_kind': recv_kind, 'rule_id': rule})
        if ptr in keyed:
            claimed.append({'obligation': 'O-REG', 'recv_kind': 'Effect',
                            'rule_id': 'effect_keyed_registration'})
        row['claimed'] = claimed
        row['effect_claim'] = any(item['recv_kind'] == 'Effect' or
                                  item['rule_id'] == 'IR-LOCAL-CREATE'
                                  for item in claimed)
        if label != 'proven' and row['effect_claim']:
            row['status'] = 'false_claim'
        elif label == 'proven' and not row['effect_claim']:
            row['status'] = 'unclaimed_proven'
        else:
            row['status'] = 'ok'
        rows.append(row)
    return rows


def run(delivery_dir, paths=None, limit=None):
    delivery = pathlib.Path(delivery_dir)
    ledger = clone_rows(paths)
    rows = []
    with zipfile.ZipFile(ZIP) as archive:
        names = sorted(name for name in archive.namelist()
                       if name.startswith('script/') and name.endswith('.lua'))
        if paths:
            names = [name for name in names if name in set(paths)]
        if limit:
            names = names[:limit]
        for index, path in enumerate(names, 1):
            ledger_rows = ledger.get(path)
            if not ledger_rows:
                continue
            src = archive.read(path).decode('utf-8')
            record_file = (delivery / 'records' /
                           (path.split('/')[-1] + '.jsonl'))
            rows.extend(check_script(path, src, ledger_rows, record_file))
            if index % 500 == 0:
                print(f'progress {index}/{len(names)}', flush=True)
    cells = {f'{name}|{status}': count for (name, status), count
             in collections.Counter((str(row.get('identity')), row['status'])
                                     for row in rows).items()}
    return {'clone_rows': len(rows),
            'cells': dict(sorted(cells.items())),
            'false_claims': [row for row in rows
                             if row.get('status') == 'false_claim'],
            'unclaimed_proven': [row for row in rows
                                 if row.get('status') == 'unclaimed_proven'],
            'line_not_matched': [row for row in rows
                                 if row.get('status') == 'line_not_matched']}


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    delivery = argv[0] if argv else 'script_model/_out/pool_delivery_full3'
    limit = int(argv[1]) if len(argv) > 1 else None
    result = run(delivery, limit=limit)
    print(json.dumps(result['cells'], ensure_ascii=False))
    print('rows', result['clone_rows'],
          'false claims', len(result['false_claims']),
          'unclaimed proven', len(result['unclaimed_proven']),
          'line not matched', len(result['line_not_matched']))
    return result


if __name__ == '__main__':
    main()
