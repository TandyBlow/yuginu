# -*- coding: utf-8 -*-
"""closure_pool — 全池「认领可达」预览：按冻结总账逐脚本分派既有构造器。

用途与边界（重要）：
- 这是**测量**，不是闭合交付。产物不是 closure_records/cards/run 三件套，
  不冒充冻结合同的验收对象；它只回答「按现行判据，每个脚本的开放实例里
  有多少能被既有构造器认领、剩下的是哪一族」。
- Ω 逐脚本取总账 translation[] 的 gap/unproven 原文键（不发明键）；
- 构造器与试点同一批（closure_run._dispatch），不新增判据；
- O-FIDELITY 不在此重算（保真扫描单独有全池实测记录），此处只按族计数。
"""
import json
import pathlib
import sys

from . import (closure_actions, closure_deps, closure_handler_bind,
               closure_identity, closure_inputs, closure_run, closure_rules,
               closure_v2)

DOMAIN_PATH = 'script/utility.lua'


def _open_instances(rows):
    """该脚本全部开放实例（gap/unproven），键取总账原文。"""
    out = []
    for row in rows:
        for inst in row['translation']:
            if inst['status'] in ('gap', 'unproven'):
                out.append((row, inst))
    return out


def _card_row(path, rows, rules, versions, detail=False):
    open_inst = _open_instances(rows)
    omega = {inst['id'] for _row, inst in open_inst}
    index = {(row['path'], row['ptr']): row for row in rows}
    closure_handler_bind.bind(omega, closure_inputs.DOMAIN_FNS, index)
    claimed, unclaimed = {}, []
    error = None
    for row, inst in open_inst:
        if inst['obligation'] == 'O-FIDELITY':
            unclaimed.append(inst)
            continue
        try:
            records = closure_run._dispatch(row, rules, index, versions)
        except Exception as exc:  # 逐实例隔离：坏实例不拖垮整卡账
            error = f'{type(exc).__name__}: {exc}'
            records = []
        hit = [r for r in records if r['id'] == inst['id']]
        if hit:
            claimed[inst['id']] = inst['obligation']
        else:
            unclaimed.append(inst)
    by_family = {}
    for obligation in sorted({i['obligation'] for _r, i in open_inst}):
        total = sum(1 for _r, i in open_inst if i['obligation'] == obligation)
        got = sum(1 for v in claimed.values() if v == obligation)
        by_family[obligation] = {'total': total, 'claimed': got,
                                 'unclaimed': total - got}
    row = {'path': path,
            'instances_total': len(open_inst),
            'claimed': len(claimed),
            'unclaimed': len(unclaimed),
            'by_family': by_family,
            'unclaimed_samples': {ob: [i['id'] for i in unclaimed
                                       if i['obligation'] == ob][:2]
                                  for ob in sorted({i['obligation']
                                                    for i in unclaimed})},
            'error': error}
    if detail:  # 仅测试/诊断用：把认领面落盘以便逐键对账
        row['claimed_ids'] = sorted(claimed)
    return row


def _ledger_groups(wanted=None):
    """按 path 流式分组（总账按 path 排序，内存只驻留一个脚本的行）。"""
    current, rows = None, []
    with open(closure_inputs.resolve_ledger(), encoding='utf-8') as stream:
        for line in stream:
            head = line[:100]
            path = head.split('"path": "', 1)[1].split('"', 1)[0]
            if wanted is not None and path not in wanted:
                continue
            if path != current:
                if current is not None:
                    yield current, rows
                current, rows = path, []
            rows.append(json.loads(line))
    if current is not None:
        yield current, rows


def versions_of(rules):
    return {'criteria': rules.criteria['version'],
            'primitives': rules.primitives['version'],
            'fields': rules.fields['version'],
            'roster_sha256': closure_run._roster_sha()}


def setup():
    """装载冻结合同并绑定各构造器的只读上下文（分派前置条件）。"""
    rules = closure_rules.Rules(closure_inputs.load_contract())
    versions = versions_of(rules)
    closure_deps.bind(rules)
    closure_actions.bind(rules)
    closure_identity.STD_NAMES = {
        e['sig'].split('(')[0]
        for e in rules.primitives.get('lua_std_primitives', [])}
    closure_identity.LIB_DOMAINS = {
        e['domain'] for e in rules.primitives.get('lib_domain_functions', [])
        if e.get('domain')}
    return rules, versions


def preview(out_dir, wanted=None, detail=False, progress=1000):
    rules, versions = setup()
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    card_rows, family = [], {}
    target = out / 'pool_preview.jsonl'
    with target.open('w', encoding='utf-8', newline='\n') as stream:
        for path, rows in _ledger_groups(wanted):
            closure_v2._cache.clear()  # 逐脚本释放：13k 文档不能常驻内存
            card = _card_row(path, rows, rules, versions, detail)
            card['script_sha256'] = rows[0]['source_sha256']
            card_rows.append(card)
            stream.write(json.dumps(card, ensure_ascii=False,
                                    sort_keys=True) + '\n')
            for obligation, counts in card['by_family'].items():
                acc = family.setdefault(obligation, {'total': 0, 'claimed': 0,
                                                     'unclaimed': 0})
                for key in counts:
                    acc[key] += counts[key]
            if progress and len(card_rows) % progress == 0:
                print(f'progress {len(card_rows)} cards '
                      f'{sum(c["instances_total"] for c in card_rows)} sites',
                      file=sys.stderr, flush=True)
    summary = {'schema': 'closure-pool-preview-v1',
               'scripts': len(card_rows),
               'closed_candidates': sum(1 for c in card_rows
                                        if not c['unclaimed']),
               'instances_total': sum(c['instances_total'] for c in card_rows),
               'claimed': sum(c['claimed'] for c in card_rows),
               'unclaimed': sum(c['unclaimed'] for c in card_rows),
               'by_family': dict(sorted(family.items()))}
    (out / 'pool_preview.json').write_text(
        json.dumps(summary, ensure_ascii=False, sort_keys=True, indent=1)
        + '\n', encoding='utf-8', newline='\n')
    return summary


def closure_runmeta_write(path, rows):
    text = '\n'.join(json.dumps(row, ensure_ascii=False, sort_keys=True)
                     for row in rows)
    path.write_text(text + ('\n' if rows else ''), encoding='utf-8',
                    newline='\n')
