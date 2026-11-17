# -*- coding: utf-8 -*-
"""ledger_integrity — 冻结总账与 backlog 的内部一致性核验。

核 1,212,575 行总账的逐条 `translation`：
- id == `<path>#<ptr>#<obligation>`；全局唯一；
- obligation 属于 backlog 登记的 15 个义务码；
- status ∈ {gap, unproven, translated, not_applicable}；
- open（gap/unproven）必须带 17 组之一的 gap_id；closed 不得带；
- 每组 open 实例数与去重卡数必须等于 backlog 的 call_sites／cards。
"""
import argparse
import collections
import hashlib
import json
import pathlib
import re

_PATH_RE = re.compile(rb'"path":\s*"([^"]+)"')
OPEN = ('gap', 'unproven')
STATUSES = ('gap', 'unproven', 'translated', 'not_applicable')


def _file_sha(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest()


def run(ledger_path, backlog_path, out_dir):
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    backlog = json.loads(pathlib.Path(backlog_path).read_text(encoding='utf-8'))
    expected = {item['id']: item for item in backlog['items']}
    obligations = {item['obligation'] for item in backlog['items']}
    totals = collections.Counter()
    counts = collections.Counter()
    cards = collections.defaultdict(set)
    seen = set()
    roles = collections.Counter()
    examples = []

    for raw in open(ledger_path, 'rb'):
        match = _PATH_RE.search(raw)
        if match is None:
            continue
        row = json.loads(raw.decode('utf-8'))
        path = row['path']
        ptr = row.get('ptr')
        totals['rows'] += 1
        for entry in row.get('translation') or []:
            totals['entries'] += 1
            ident = entry.get('id')
            obligation = entry.get('obligation')
            status = entry.get('status')
            gap = entry.get('gap_id')
            base = f'{path}#{ptr}#{obligation}'
            if ident == base:
                pass
            elif ident and ident.startswith(base + '#') and                     len(ident) > len(base) + 1:
                totals['id_with_role'] += 1
                roles[ident[len(base) + 1:]] += 1
            else:
                totals['C23_id_format'] += 1
            if ident in seen:
                totals['C23_id_duplicate'] += 1
            else:
                seen.add(ident)
            if obligation not in obligations:
                totals['C23_obligation'] += 1
            if status not in STATUSES:
                totals['C23_status'] += 1
                continue
            if status in OPEN:
                if gap not in expected:
                    totals['C23_gap_id'] += 1
                    continue
                counts[gap] += 1
                cards[gap].add(path)
            elif gap is not None:
                totals['C23_closed_with_gap'] += 1
            if len(examples) < 20 and (
                    totals['C23_id_format'] or totals['C23_id_duplicate']
                    or totals['C23_obligation'] or totals['C23_status']
                    or totals['C23_gap_id'] or totals['C23_closed_with_gap']):
                examples.append({'path': path, 'ptr': ptr,
                                 'obligation': obligation, 'status': status,
                                 'gap_id': gap})

    for group, item in expected.items():
        if counts[group] != item['call_sites']:
            totals['C23_group_count'] += 1
        if len(cards[group]) != item['cards']:
            totals['C23_group_cards'] += 1
    payload = {'inputs': {'ledger': str(ledger_path),
                          'ledger_sha256': _file_sha(ledger_path),
                          'backlog': str(backlog_path),
                          'backlog_sha256': _file_sha(backlog_path)},
               'totals': dict(sorted(totals.items())),
               'groups': {group: {'open': counts[group],
                                  'cards': len(cards[group]),
                                  'backlog_sites': expected[group]['call_sites'],
                                  'backlog_cards': expected[group]['cards']}
                          for group in sorted(expected)},
               'roles': dict(sorted(roles.items())),
               'examples': examples}
    (out / 'summary.json').write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')
    return payload


def main(argv=None):
    parser = argparse.ArgumentParser(description='总账/backlog 一致性核验')
    parser.add_argument('--ledger',
                        default='script_model/_out/completeness_final/'
                                'node_ledger.jsonl')
    parser.add_argument('--backlog',
                        default='script_model/_out/completeness_final/'
                                'backlog.json')
    parser.add_argument('--out', required=True)
    args = parser.parse_args(argv)
    summary = run(args.ledger, args.backlog, args.out)
    print(json.dumps(summary['totals'], ensure_ascii=False, sort_keys=True))


if __name__ == '__main__':
    main()
