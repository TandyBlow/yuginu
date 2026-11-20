# -*- coding: utf-8 -*-
"""acceptance — 逐脚本验收判定（把「还差什么」变成可数的每卡一张单子）。

总目标的完成条件是「固定全集逐脚本通过验收、未完成缺口为零」。这里把已有的四类证据
汇到一张单子上，逐脚本给出**可证伪的**判定，不新造判据：

| 输入 | 说明 |
| --- | --- |
| 交付记录 | `records/<card>.jsonl`，逐条义务记录 |
| 独立第二实现核验 | `per_script.jsonl`：受检字段内一致 / 如实未判 / 不一致 |
| 源码→记录覆盖 | `coverage.jsonl`：每个义务枚举了多少源码位点、记录了多少、漏了哪些 |
| 逐实例账本 | `instances.jsonl`：冻结账本里该卡的每个开放实例被分到哪一类 |

判定只有三种，互斥：

- `blocked`：有**矛盾**或**缺记录**。矛盾＝独立实现判出差异（`differs>0`）；
  缺记录＝该卡有 `no_record` 实例，或有「终点在合同里却没记录」的源码位点。
- `accepted_unverified`：无矛盾、无缺记录，但仍有**如实未判**的受检字段
  （`receiver_grounded_only`、`endpoint_not_in_contract`、`rule_unchecked`）。
- `accepted_clean`：无矛盾、无缺记录、无未判。

注意：`accepted_unverified` **不是**「已验收」。它表示「按现行口径没有发现矛盾，但有字段
核验不了」；等 ABI 参数种类等裁定落地后，这批会重新分流（见 `ruling-abi-typing-v1.md`）。
"""
import collections
import json
import pathlib

VERDICTS = ('blocked', 'accepted_unverified', 'accepted_clean')

# 缺口代码：每条都要能指回一个可核对的数字
BLOCK_CODES = {
    'differs': '独立第二实现在受检字段内判出差异',
    'instance_no_record': '冻结账本里的开放实例没有任何交付记录，且不属待裁定项',
    'source_unrecorded_read': '合同终点的纯读取位点没有记录（真实缺口）',
}

# 待裁定项：账本要求逐实例记录，但记录形态/归属还没裁定，不能算缺陷、也不能算通过
PENDING_RULINGS = {
    'script_level_no_instance_record': 'O-FIDELITY 的逐实例记录形态（Q-§8）',
    'other_obligation_same_ptr': '兄弟义务覆盖是否算完成（Q6/Q11）',
}

# 只有结构原子（struct_slot：node_kind/child_keys/op/literal/const_ref/name）覆盖的实例：
# 冻结合同没有能表达「调用了哪个终点、实参是什么」的载荷类型（Q-CONTRACT-DOMAIN）
STRUCTURE_ONLY_NOTE = ('仅有结构原子覆盖（struct_slot 不含终点与实参），'
                       '合同无对应载荷类型，待裁定 Q-CONTRACT-DOMAIN')

# 覆盖里这些 kind 已有归属：创建→O-REG 生命周期，注册→O-REG，装配→O-DECL-ATTR，
# 提示（hint）归属待裁定。它们出现在 O-DEP 的未记录里不是漏项。
COVERED_KINDS = ('creation', 'registration', 'assembly', 'engine_assembly')

# 未判代码：不算矛盾，但也**不算**通过
UNVERIFIED_CODES = {
    'receiver_grounded_only': '接收者只有绑定依据（参数种类需 ABI 裁定）',
    'endpoint_not_in_contract': '终点不在冻结合同里（Q10）',
    'rule_unchecked': '身份规则未建模（Q?)',
}


def _load_jsonl(path):
    target = pathlib.Path(path)
    if not target.exists():
        return
    with target.open(encoding='utf-8') as stream:
        for line in stream:
            if line.strip():
                yield json.loads(line)


def instance_counts(instances_path):
    """逐实例账本 → ({path: {verdict: n}}, {path: {reason: n}})。

    第二个映射只统计 `no_record` 的原因：`record_same_ptr` 也会带 reason
    （`other_obligation_same_ptr`），混进来会把「兄弟义务覆盖」误报成待裁定缺口。
    """
    out = collections.defaultdict(lambda: collections.Counter())
    reasons = collections.defaultdict(collections.Counter)
    for row in _load_jsonl(instances_path):
        path = row['path']
        out[path][row['verdict']] += 1
        if row['verdict'] == 'no_record' and row.get('reason'):
            reasons[path][row['reason']] += 1
        if row['verdict'] == 'record_same_ptr' and                 tuple(row.get('other_obligations') or ()) == ('O-REPR-STRUCT',):
            out[path]['structure_only'] += 1
    return out, reasons


def coverage_gaps(coverage_path):
    """源码→记录覆盖 → {path: (真实缺口, 待裁定项)}。

    只把**纯读取**（合同终点的读取调用）没有记录算真实缺口；创建/注册/装配位点已有
    对应义务的记录，`hint` 的归属待裁定（Q-HINT），两者单列不混进来。
    """
    gaps, pending = {}, {}
    for row in _load_jsonl(coverage_path):
        problems = []
        pending_items = []
        for obligation, stats in (row.get('by_obligation') or {}).items():
            missing = stats.get('unrecorded_with_contract_endpoint') or 0
            if not missing:
                continue
            by_kind = stats.get('unrecorded_by_kind') or {}
            real = missing - sum(count for kind, count in by_kind.items()
                                 if kind in COVERED_KINDS or kind == 'hint')
            if real > 0:
                problems.append({'obligation': obligation,
                                 'unrecorded_with_contract_endpoint': real,
                                 'sample': (stats.get('unrecorded_sample') or [])[:5]})
            if missing - real:
                pending_items.append({'obligation': obligation,
                                      'covered_or_pending': missing - real,
                                      'by_kind': by_kind})
        if problems:
            gaps[row['path']] = problems
        if pending_items:
            pending[row['path']] = pending_items
    return gaps, pending


def judge(path, verification, instances, reasons, gaps, pending=None):
    """单卡判定 + 缺口清单。"""
    record = {'path': path}
    blocked = []
    unverified = []
    differs = verification.get('differs') or 0
    if differs:
        blocked.append({'code': 'differs', 'count': differs})
    pending_rulings = []
    no_record = instances.get('no_record') or 0
    if no_record:
        defect = sum(count for reason, count in reasons.items()
                     if reason not in PENDING_RULINGS)
        waiting = no_record - defect
        if defect:
            blocked.append({'code': 'instance_no_record', 'count': defect,
                            'reasons': {reason: count
                                        for reason, count in sorted(reasons.items())
                                        if reason not in PENDING_RULINGS}})
        if waiting:
            pending_rulings.append({
                'count': waiting,
                'reasons': {reason: count
                            for reason, count in sorted(reasons.items())
                            if reason in PENDING_RULINGS},
                'note': {reason: PENDING_RULINGS[reason]
                         for reason in sorted(reasons) if reason in PENDING_RULINGS}})
    structure_only = instances.get('structure_only') or 0
    if structure_only:
        pending_rulings.append({'count': structure_only,
                                'note': STRUCTURE_ONLY_NOTE})
    for item in pending or []:
        pending_rulings.append({'count': item['covered_or_pending'],
                                'obligation': item['obligation'],
                                'note': '创建/注册/装配位点已有对应义务记录，或 hint '
                                        '归属待裁定（Q-HINT）'})
    if gaps:
        blocked.append({'code': 'source_unrecorded_read',
                        'count': sum(item['unrecorded_with_contract_endpoint']
                                     for item in gaps),
                        'by_obligation': gaps})
    for name, count in sorted((verification.get('statuses') or {}).items()):
        if name == 'agrees':
            continue
        if count:
            unverified.append({'code': name, 'count': count,
                               'note': UNVERIFIED_CODES.get(name, name)})
    record.update({
        'records': verification.get('records') or 0,
        'agrees': verification.get('agrees') or 0,
        'unjudged': verification.get('unjudged') or 0,
        'instances': dict(instances),
        'blocked': blocked,
        'unverified': unverified,
        'pending_rulings': pending_rulings})
    if blocked:
        record['verdict'] = 'blocked'
    elif unverified:
        record['verdict'] = 'accepted_unverified'
    else:
        record['verdict'] = 'accepted_clean'
    return record


def run(delivery_dir, run_dir, ledger_instances, out_dir, wanted=None):
    """逐脚本出单 → `scripts.jsonl` + `summary.json`。"""
    delivery = pathlib.Path(delivery_dir)
    run_path = pathlib.Path(run_dir)
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    verification = {}
    for row in _load_jsonl(run_path / 'per_script.jsonl'):
        verification[row['path']] = row
    instances, reasons = instance_counts(ledger_instances)
    gaps, pending = coverage_gaps(run_path / 'coverage.jsonl')
    wanted = set(wanted) if wanted else None
    summary = collections.Counter()
    by_reason = collections.Counter()
    lines = []
    for path in sorted(verification):
        if wanted is not None and path not in wanted:
            continue
        record = judge(path, verification[path], instances.get(path, {}),
                       reasons.get(path, {}), gaps.get(path),
                       pending.get(path))
        summary[record['verdict']] += 1
        for item in record['blocked']:
            by_reason[item['code']] += 1
        for item in record['unverified']:
            by_reason[item['code']] += 1
        if record['pending_rulings']:
            by_reason['pending_ruling'] += 1
        lines.append(json.dumps(record, ensure_ascii=False, sort_keys=True))
    (out / 'scripts.jsonl').write_text(
        ('\n'.join(lines) + '\n') if lines else '', encoding='utf-8')
    payload = {'delivery': str(delivery), 'run': str(run_path),
               'instances': str(ledger_instances),
               'scripts': sum(summary.values()),
               'verdicts': dict(sorted(summary.items())),
               'blocking_reasons': dict(sorted(by_reason.items())),
               'notes': {
                   'blocked': '有矛盾或缺记录，必须修代码或补记录',
                   'accepted_unverified': '无矛盾无缺记录，但有字段核验不了（不算通过）',
                   'accepted_clean': '三者皆无'}}
    (out / 'summary.json').write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')
    return payload
