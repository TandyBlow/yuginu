# -*- coding: utf-8 -*-
"""verify_closure_independent — 独立折叠重算 closed（零生产导入）。

从冻结 roster+records 独立重算每张根卡/每个域的 claimed/unclaimed 与
translation_status，与 closure_cards 逐字段全等；root closed 要求
supported_domains 全 closed；run.json counts 与卡片行自洽；产物无
provenance 字段。exit 0=全部成立。
"""
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
CONTRACT = HERE / 'closure_contract'
DEFAULT_OUT = HERE.parents[1] / '_out/closure_pilot_p1'


def jsonl(path):
    return [json.loads(l) for l in pathlib.Path(path).read_text(
        encoding='utf-8').splitlines() if l]


def _reach(start, edges):
    adj = {}
    for edge in edges.values():
        adj.setdefault(edge['from'], set()).add(edge['to'])
    seen, stack = set(), [start]
    while stack:
        for nxt in adj.get(stack.pop(), ()):
            if nxt not in seen:
                seen.add(nxt)
                stack.append(nxt)
    return seen


def main(out_dir=DEFAULT_OUT):
    out = pathlib.Path(out_dir)
    from verify_closure_contract import validate
    failures = list(validate(out_dir))
    omega, edges, base_paths = set(), {}, []
    roster = jsonl(CONTRACT / 'domain_roster.jsonl')
    for row in roster:
        sec = row.get('section')
        if sec == 'key':
            omega.add(row['id'])
        elif sec == 'edge':
            edges[row['edge']] = row
        elif sec == 'root_base':
            base_paths.append(row)
    records = jsonl(out / 'closure_records.jsonl')
    cards = jsonl(out / 'closure_cards.jsonl')
    claimed = {r['id'] for r in records}
    root_ids = {k for k in omega if not k.startswith('script/utility.lua#')}
    dom_ids = omega - root_ids
    dom_fn = {k: k.split('#')[1].split('/')[2] for k in dom_ids}
    dom_status = {}
    for fn in sorted(set(dom_fn.values())):
        keys = {k for k in dom_ids if dom_fn[k] == fn}
        dom_status[fn] = 'closed' if keys <= claimed else 'gap_listed'
    for card in cards:
        if card['scope'] == 'domain':
            want = dom_status[card['domain_id']]
            if card['translation_status'] != want:
                failures.append(f'domain_status@{card["domain_id"]}')
            if card['claimed'] != sum(1 for k in dom_ids
                                      if dom_fn[k] == card['domain_id']):
                failures.append(f'domain_claimed@{card["domain_id"]}')
            continue
        path = card['path']
        keys = {k for k in root_ids if k.startswith(path + '#')}
        mine_claimed = sum(1 for k in keys if k in claimed)
        supported = sorted(_reach(path, edges))
        want = 'closed' if mine_claimed == len(keys) and all(
            dom_status[d] == 'closed' for d in supported) else 'gap_listed'
        if card['claimed'] != mine_claimed \
                or card['unclaimed'] != len(keys) - mine_claimed \
                or card['translation_status'] != want:
            failures.append(f'root_fold@{path}')
        if card['supported_domains'] != supported:
            failures.append(f'supported_domains@{path}')
    run = json.loads((out / 'closure_run.json').read_text(encoding='utf-8'))
    counts = run['counts']
    n_closed = sum(1 for c in cards if c['scope'] == 'root'
                   and c['translation_status'] == 'closed')
    if counts['claimed'] != len(claimed) or counts['unclaimed'] != 0 \
            or counts['cards_closed'] != n_closed:
        failures.append('run_counts_mismatch')
    blob = (out / 'closure_records.jsonl').read_text(encoding='utf-8') \
        + (out / 'closure_cards.jsonl').read_text(encoding='utf-8')
    for word in ('declared_path', 'provenance-only', 'source_db'):
        if word in blob:
            failures.append(f'provenance_field_in_artifacts:{word}')
    print(f'independent: cards={len(cards)} closed={n_closed} '
          f'claimed={len(claimed)} failures={failures or "none"}')
    return 1 if failures else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else DEFAULT_OUT))
