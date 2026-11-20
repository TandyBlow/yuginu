# -*- coding: utf-8 -*-
"""acceptance_q7_impact — Q-§7 实例在逐脚本验收中的判定影响（只读，不改 accepted 逻辑）。

现有 `acceptance.py` 把 `effect_key_without_records` 当作真实缺口（blocked）。
本片只计算：若把该原因按 Q-§7 待裁定处理，当前 blocked 卡会落到哪种判定。
"""
import argparse
import collections
import json
import pathlib


def run(scripts_path, out_dir):
    totals = collections.Counter()
    alt = collections.Counter()
    samples = []
    with open(scripts_path, encoding='utf-8') as stream:
        for line in stream:
            record = json.loads(line)
            if record.get('verdict') != 'blocked':
                continue
            totals['blocked'] += 1
            blocks = record.get('blocked') or []
            q7_only = all(
                block.get('code') == 'instance_no_record' and
                set((block.get('reasons') or {})) ==
                {'effect_key_without_records'} for block in blocks)
            if not q7_only:
                totals['other_blocked'] += 1
                continue
            totals['q7_blocked'] += 1
            verdict = ('accepted_unverified' if record.get('unverified')
                       else 'accepted_clean')
            alt[verdict] += 1
            if len(samples) < 20:
                samples.append({'path': record.get('path'),
                                'unverified': [item.get('code') for item in
                                               record.get('unverified') or []],
                                'pending': len(record.get('pending_rulings')
                                               or [])})
    payload = {'inputs': {'scripts': str(scripts_path)},
               'totals': dict(sorted(totals.items())),
               'alternative_verdicts': dict(sorted(alt.items())),
               'samples': samples}
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / 'summary.json').write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')
    return payload


def main(argv=None):
    parser = argparse.ArgumentParser(description='Q-7 验收判定影响')
    parser.add_argument('--scripts', required=True)
    parser.add_argument('--out', required=True)
    args = parser.parse_args(argv)
    summary = run(args.scripts, args.out)
    print(json.dumps({key: summary[key] for key in
                      ('totals', 'alternative_verdicts')},
                     ensure_ascii=False, sort_keys=True))


if __name__ == '__main__':
    main()
