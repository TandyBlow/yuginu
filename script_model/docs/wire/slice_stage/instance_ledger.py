# -*- coding: utf-8 -*-
"""instance_ledger — 2,647,430 个开放实例的**逐实例**对账。

总目标要求「以现有 2,647,430 个开放实例、17 组缺口建立起始账本，逐项保留完成记录」。
`gfamily_ledger.py` 只能覆盖冻结账本里每组 20 个样本位点（340 个）；本模块走另一条路：
**直接读冻结账本自己列出的实例**（每行 `translation` 里逐条 `{id, obligation, status}`），
所以分母就是 2,647,430，不需要重算，也不可能通过改口径变小。

每条实例的判定只有四种，互斥且穷举：

| 判定 | 含义 |
| --- | --- |
| `record_exact` | 交付里有**同一 id** 的记录（指针、义务都对得上） |
| `record_same_ptr` | 交付里有**同一指针**但别的义务的记录（兄弟义务覆盖） |
| `record_effect_prefix` | 实例指针在 `/effects/N/...` 下，交付有 `/effects/N` 的效果级记录 |
| `no_record` | 交付里没有对应记录；`reason` 说明是哪一类（见 `REASONS`） |

`no_record` 的 `reason` 不是猜的，按指针形态现场取证据：

- `/functions/...` 语句指针：在 V2 文档里解析该节点，看它是调用、调用的是不是合同终点；
- `/effects/N`、`/effects/N/attrs/k`：看该效果键上有没有任何交付记录；
- 其它形态：`pointer_shape_unknown`，单列不隐藏。

**边界**：`record_exact` 只说明「有这个 id 的记录」，**不**说明记录内容正确——内容正确性
由独立第二实现按受检字段判（`second-impl-scoped-evidence-v1.md`）。本账本不宣称任何
实例「已验收」。
"""
import collections
import json
import pathlib

from . import source_obligations

OPEN_STATUSES = ('gap', 'unproven')

REASONS = {
    'statement_not_a_call': '该语句不是调用（赋值/控制流/字面量），没有可对账的终点',
    'statement_endpoint_not_in_contract': '调用终点不在冻结合同里（Q10 范围）',
    'statement_endpoint_in_contract': '终点在合同里但交付没记录（真实缺口）',
    'statement_pointer_unresolved': '语句指针在 V2 文档里解析不到',
    'effect_key_without_records': '该 /effects/N 键上没有任何交付记录',
    'effect_attr_without_records': '该效果属性槽所属的 /effects/N 没有任何交付记录',
    'pointer_shape_unknown': '指针形态不在已知分类里',
    'script_level_no_instance_record': '脚本级义务（保真检查）不产逐实例记录',
    'other_obligation_same_ptr': '同一指针上只有别的义务的记录',
}


def _obligation_family(obligation):
    return obligation


def _record_index(records):
    """交付记录 → {id}, {指针: [义务]}, {/effects/N: True}。"""
    by_id = {}
    by_ptr = collections.defaultdict(set)
    effects = set()
    for record in records:
        by_id[record['id']] = record
        ptr = (record.get('evidence') or {}).get('source_ptr')
        if ptr:
            by_ptr[ptr].add(record.get('obligation'))
        head = record['id'].split('#')
        inst_ptr = head[1] if len(head) > 1 else None
        if inst_ptr and inst_ptr.startswith('/effects/'):
            parts = inst_ptr.split('/')
            if len(parts) > 2:
                effects.add('/'.join(parts[:3]))
    return by_id, by_ptr, effects


def _contract_endpoint_at(path, ptr, kinds):
    """语句指针处的调用终点 → (endpoint, in_contract)；不是调用返回 (None, False)。"""
    from script_model.wire import closure_v2

    node = closure_v2.try_node(path, ptr)
    if not isinstance(node, dict):
        return None, False, False
    call = node if node.get('node') in ('Call', 'Invoke') else node.get('expr')
    if not isinstance(call, dict) or call.get('node') not in ('Call', 'Invoke'):
        return None, False, True
    endpoint = source_obligations._endpoint(call)
    if not endpoint:
        return None, False, True
    return endpoint, endpoint in kinds, True


def classify(instance, path, by_id, by_ptr, effects, kinds):
    """单条实例 → {class, reason}。纯判定，不写文件。"""
    inst_id = instance['id']
    ptr = inst_id.split('#')[1] if '#' in inst_id else ''
    if inst_id in by_id:
        return {'class': 'record_exact', 'reason': None}
    obligations = by_ptr.get(ptr)
    if obligations:
        return {'class': 'record_same_ptr',
                'reason': 'other_obligation_same_ptr',
                'other_obligations': sorted(name for name in obligations if name)}
    if ptr.startswith('/effects/'):
        parts = ptr.split('/')
        key = '/'.join(parts[:3])
        if key in effects:
            return {'class': 'record_effect_prefix', 'reason': None}
        return {'class': 'no_record',
                'reason': 'effect_attr_without_records'
                if len(parts) > 3 else 'effect_key_without_records'}
    if ptr == '/source':
        return {'class': 'no_record',
                'reason': 'script_level_no_instance_record'}
    if ptr.startswith('/functions/'):
        endpoint, in_contract, resolved = _contract_endpoint_at(path, ptr, kinds)
        if not resolved:
            return {'class': 'no_record', 'reason': 'statement_pointer_unresolved'}
        if endpoint is None:
            return {'class': 'no_record', 'reason': 'statement_not_a_call'}
        return {'class': 'no_record',
                'reason': 'statement_endpoint_in_contract' if in_contract
                else 'statement_endpoint_not_in_contract'}
    return {'class': 'no_record', 'reason': 'pointer_shape_unknown'}


def run(ledger_path, delivery_dir, out_dir, limit=None, heartbeat=20000,
        progress_stream=None):
    """流式对账冻结账本里的全部开放实例 → 逐实例 jsonl + 汇总 json。"""
    from script_model.wire import closure_v2

    delivery = pathlib.Path(delivery_dir)
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    kinds = source_obligations.endpoint_kinds()
    summary = {'instances': 0, 'classes': collections.Counter(),
               'reasons': collections.Counter(),
               'by_obligation': collections.defaultdict(collections.Counter),
               'by_group': collections.defaultdict(collections.Counter)}
    current_path, records = None, []
    out_file = (out / 'instances.jsonl').open('w', encoding='utf-8', newline='\n')
    processed = 0

    def flush_path(path, rows):
        return rows

    def load_records(path):
        target = delivery / 'records' / (path.split('/')[-1] + '.jsonl')
        if not target.exists():
            return []
        with target.open(encoding='utf-8') as stream:
            return [json.loads(line) for line in stream if line.strip()]

    with open(ledger_path, encoding='utf-8') as ledger:
        for line in ledger:
            if not line.strip():
                continue
            row = json.loads(line)
            path = row['path']
            if path != current_path:
                closure_v2._cache.clear()
                current_path = path
                records = load_records(path)
                by_id, by_ptr, effects = _record_index(records)
            for instance in row.get('translation') or []:
                if instance.get('status') not in OPEN_STATUSES:
                    continue
                verdict = classify(instance, path, by_id, by_ptr, effects, kinds)
                summary['instances'] += 1
                summary['classes'][verdict['class']] += 1
                if verdict['reason']:
                    summary['reasons'][verdict['reason']] += 1
                obligation = instance.get('obligation')
                summary['by_obligation'][obligation][verdict['class']] += 1
                family = row.get('primary_class')
                summary['by_group'][family][verdict['class']] += 1
                out_file.write(json.dumps({
                    'path': path, 'ptr': instance['id'].split('#')[1],
                    'obligation': obligation, 'status': instance.get('status'),
                    'verdict': verdict['class'], 'reason': verdict['reason'],
                    'primary_class': family,
                    'gap_id': instance.get('gap_id'),
                    'other_obligations': verdict.get('other_obligations')},
                    ensure_ascii=False, sort_keys=True) + '\n')
                processed += 1
                if heartbeat and processed % heartbeat == 0:
                    if progress_stream is not None:
                        progress_stream(
                            f'progress {processed} instances {summary["instances"]}')
    out_file.close()
    payload = {'ledger': str(ledger_path),
               'delivery': str(delivery),
               'instances': summary['instances'],
               'classes': dict(sorted(summary['classes'].items())),
               'reasons': dict(sorted(summary['reasons'].items())),
               'by_obligation': {name: dict(sorted(counts.items()))
                                 for name, counts in
                                 sorted(summary['by_obligation'].items(),
                                        key=lambda item: str(item[0]))},
               'by_group': {name: dict(sorted(counts.items()))
                            for name, counts in
                            sorted(summary['by_group'].items(),
                                   key=lambda item: str(item[0]))}}
    (out / 'instance-ledger.json').write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')
    return payload
