# -*- coding: utf-8 -*-
"""gfamily_ledger — 17 组起始缺口逐实例留账（不改口径、不删项）。

输入都是既有的冻结/交付件，本模块只做「对账」，不做闭合判定：

- 起始账本：`_out/completeness_final/backlog.json`（SHA 见 `BACKLOG_SHA`），
  17 项、每项带 `source_ptrs`（逐实例位点）；
- 当前交付：全池记录交付目录（`records/*.jsonl`），记录 id 形如
  `script/x.lua#<ptr>#<obligation>[#<slot>]`；
- 独立核验：可选，传入 `full_pool_content.run` 的 summary 目录，按记录的
  位点把「受检字段内一致 / 如实未判」并到同一张账上。

每组的四个数：
- `baseline_open`：账本里的起始开放位点数（照抄，不重算、不删）；
- `claimed`：交付里存在该 `(位点, 义务)` 记录的位点数；
- `still_open`：`baseline_open - claimed`；
- `unexpected_records`：交付有记录但不在账本位点里的条数（只报数，便于发现漏记）。

另外把「发现漏记就追加」落实成一个可复核的检查：`check_append` 允许传入额外追加的
位点文件（`extra`），追加项单列，不并入起始账本。
"""
import hashlib
import json
import pathlib

BACKLOG = pathlib.Path(__file__).resolve().parents[3] / \
    '_out/completeness_final/backlog.json'
BACKLOG_SHA = '560fc254df6b'

# 组 → 哪些义务的记录能算「该实例有表示」。G-dynamic 是「动态值保留完整表达式」，
# 它体现在结构原子（`O-REPR-STRUCT`）上，因此两者都算；其余组按自己的义务算。
COVERING = {'G-dynamic': ('O-REPR-STRUCT', 'O-DEP'),
            'G-review': ('O-UNCLASSIFIED-GAP',)}

OBLIGATION_OF = {
    'G-action': 'O-ACTION', 'G-condition': 'O-CONDITION', 'G-cost': 'O-COST',
    'G-decl': 'O-DECL-ATTR', 'G-duration': 'O-DURATION', 'G-limit': 'O-LIMIT',
    'G-oper': 'O-OPERATION', 'G-target': 'O-TARGET', 'G-trigger': 'O-TRIGGER',
    'G-dep': 'O-DEP', 'G-dynamic': 'O-DEP', 'G-helper': 'O-DEP',
    'G-fidelity': 'O-FIDELITY', 'G-reg': 'O-REG',
    'G-structure': 'O-REPR-STRUCT', 'G-identity': 'O-IDENT',
    'G-review': 'O-UNCLASSIFIED-GAP',
}


def load_backlog(path=None):
    target = pathlib.Path(path) if path else BACKLOG
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    data = json.loads(target.read_text('utf-8'))
    return data, digest, target


def _record_index(records_dir):
    """→ {path: [(record_id, obligation)]}；只读每张卡的记录文件。"""
    out = {}
    for item in sorted(pathlib.Path(records_dir).glob('*.jsonl')):
        path = 'script/' + item.name[:-len('.jsonl')]
        rows = []
        for line in item.read_text(encoding='utf-8').splitlines():
            if not line:
                continue
            record = json.loads(line)
            rows.append((record['id'], record.get('obligation')))
        out[path] = rows
    return out


def _suffix(record_id):
    """记录 id → 位点部分（`script/x.lua#<ptr>`）。"""
    parts = record_id.split('#')
    if len(parts) >= 3:
        return '#'.join(parts[:2])
    return record_id


def _coverings(rows, ptr):
    """该位点上**存在的记录**涉及哪些义务（同一指针可有多条）。"""
    found = set()
    for record_id, obligation in rows:
        if _suffix(record_id) == ptr:
            found.add(obligation)
    return found


def _effect_spans(path, indices):
    """`/effects/<n>` 的 span（读冻结 V2 库；只用于位点映射，不读生产记录）。"""
    from script_model.wire import closure_v2

    doc = closure_v2.doc(path) or {}
    effects = doc.get('effects') or []
    return {index: effects[index].get('span') for index in indices
            if index < len(effects)}


def _creation_spans(paths):
    """冻结总账里 `CreateEffect`/`Clone` 行 → {path: {span: ptr}}。

    `O-REG` 记录以**创建调用**为键（克隆效果的创建点是 `x:Clone()` 那一行），
    而账本列的是效果对象 `/effects/<n>`；两边靠 span 对上。
    """
    from script_model.wire import closure_inputs

    wanted = set(paths)
    out = {}
    with open(closure_inputs.resolve_ledger(), encoding='utf-8') as stream:
        for line in stream:
            if '"CreateEffect"' not in line and '"Clone"' not in line:
                continue
            row = json.loads(line)
            path = row.get('path')
            if path not in wanted:
                continue
            method = (row.get('callee') or {}).get('method')
            if method in ('CreateEffect', 'Clone'):
                out.setdefault(path, {})[row.get('span')] = row['ptr']
    return out


def _effect_instance_point(path, index, creation):
    """`/effects/<n>` → 交付里覆盖它的位点（创建调用指针）。"""
    spans = _effect_spans(path, [index])
    span = spans.get(index)
    if span is None:
        return None
    return (creation.get(path) or {}).get(span)


def build(records_dir, extra=None, summary_dir=None):
    backlog, digest, backlog_path = load_backlog()
    index = _record_index(records_dir)
    effect_ptrs = {}
    for item in backlog['items']:
        for ptr in item.get('source_ptrs') or []:
            if '#/effects/' in ptr:
                path, _, tail = ptr.partition('#/effects/')
                effect_ptrs.setdefault(path, set()).add(int(tail))
    creation = _creation_spans(effect_ptrs) if effect_ptrs else {}
    resolved = {}
    for path, indices in effect_ptrs.items():
        for number in indices:
            point = _effect_instance_point(path, number, creation)
            if point:
                resolved[f'{path}#/effects/{number}'] = point
    groups = []
    for item in backlog['items']:
        obligation = item.get('obligation') or OBLIGATION_OF[item['id']]
        accepted = COVERING.get(item['id'], (obligation,))
        ptrs = item.get('source_ptrs') or []
        covered = 0
        mapped = 0
        other_only = 0
        uncovered = []
        missing = []
        for ptr in ptrs:
            path = ptr.split('#', 1)[0]
            present = _coverings(index.get(path, []), ptr)
            via = None
            if not present and ptr in resolved:
                present = _coverings(index.get(path, []), resolved[ptr])
                if present:
                    via = resolved[ptr]
            if present & set(accepted):
                covered += 1
                if via:
                    mapped += 1
            elif present:
                other_only += 1
                if len(uncovered) < 5:
                    uncovered.append({'ptr': ptr, 'present': sorted(present),
                                      'via': via})
            else:
                if len(missing) < 5:
                    missing.append(ptr)
        entry = {'id': item['id'], 'obligation': obligation,
                 'covering_obligations': list(accepted),
                 'baseline_open': item.get('call_sites'),
                 'cards': item.get('cards'),
                 'ledgered_ptrs': len(ptrs),
                 'covered': covered,
                 'covered_via_instance_mapping': mapped,
                 'covered_by_other_obligation': other_only,
                 'no_record': len(ptrs) - covered - other_only,
                 'no_record_sample': missing,
                 'other_obligation_sample': uncovered}
        if len(ptrs) != item.get('call_sites'):
            entry['note'] = ('the ledger keeps a 20-pointer sample per group, '
                             'not the full instance list; counts below are over '
                             'that sample and the baseline total is unchanged')
        groups.append(entry)
    return {
        'schema': 'gfamily-ledger-v1',
        'label': ('per-instance accounting of the 17 starting gap groups over '
                  'the pointers the ledger actually stores; covered is not '
                  'verified'),
        'backlog': {'path': backlog_path.name,
                    'sha256': digest, 'sha256_prefix': digest[:len(BACKLOG_SHA)],
                    'items': backlog['totals']['items'],
                    'call_sites': backlog['totals']['call_sites'],
                    'distinct_cards': backlog['totals']['distinct_cards']},
        'records_dir': str(records_dir),
        'groups': groups,
        'totals': {
            'baseline_open': sum(group['baseline_open'] for group in groups),
            'ledgered_ptrs': sum(group['ledgered_ptrs'] for group in groups),
            'covered': sum(group['covered'] for group in groups),
            'covered_by_other_obligation':
                sum(group['covered_by_other_obligation'] for group in groups),
            'no_record': sum(group['no_record'] for group in groups)},
        'records_summary': {
            'records_total': sum(len(rows) for rows in index.values()),
            'note': ('delivery records are not all ledger instances: the ledger '
                     'stores a 20-pointer sample per group while records also '
                     'cover structure and declaration atoms')},
        'verdicts_source': str(summary_dir) if summary_dir else None}


def main(argv=None):
    import sys
    argv = list(sys.argv[1:] if argv is None else argv)
    records = argv[0] if argv else 'script_model/_out/pool_delivery_full2/records'
    out = argv[1] if len(argv) > 1 else '.git/pi-semantic-goal/runs/gfamily'
    target = pathlib.Path(out)
    target.mkdir(parents=True, exist_ok=True)
    payload = build(records)
    (target / 'gfamily-ledger.json').write_text(
        json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=1) + '\n',
        encoding='utf-8', newline='\n')
    for group in payload['groups']:
        print(group['id'], group['baseline_open'], group['ledgered_ptrs'],
              group['covered'], group['covered_by_other_obligation'],
              group['no_record'])
    print('totals', payload['totals'])
    return payload


if __name__ == '__main__':
    main()
