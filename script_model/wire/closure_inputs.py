# -*- coding: utf-8 -*-
"""closure_inputs — 冻结合同装载（SHA 闸）+ Ω/R_base/边 + 冻结总账行。

manifest 逐件校验（漂移即 frozen_contract_drift 拒收）；Ω 只装 section=key
（开放实例），R_base 单独保存；请求卡与依赖域的冻结总账行按 (path, ptr)
索引供构造器使用。
"""
import hashlib
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
CONTRACT = ROOT / 'script_model/docs/wire/closure_contract'
LEDGER = ROOT / 'script_model/_out/completeness_fix_f40264b/node_ledger.jsonl'
REQUEST = [f'script/c{n}.lua' for n in
           (11125718, 18724123, 64342551, 26439287, 68018709, 18325492,
            64892035, 16229315)]
DOMAIN_FNS = ('Auxiliary.AddCodeList', 'Auxiliary.EnableChangeCode',
              'Auxiliary.TRUE', 'bit.band')


def _sha(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()


def load_contract():
    manifest = json.loads((CONTRACT / 'manifest.json').read_text(
        encoding='utf-8'))
    for name, expected in manifest['files'].items():
        if _sha(CONTRACT / name) != expected:
            raise ValueError(f'frozen_contract_drift: {name}')
    return {name: json.loads((CONTRACT / name).read_text(encoding='utf-8'))
            for name in manifest['files'] if name.endswith('.json')}


def load_roster():
    omega, base, edges, cls, base_rows = set(), set(), {}, {}, {}
    with (CONTRACT / 'domain_roster.jsonl').open(encoding='utf-8') as f:
        for line in f:
            row = json.loads(line)
            sec = row.get('section')
            if sec == 'key':
                omega.add(row['id'])
            elif sec == 'root_base':
                base.add(row['id'])
                base_rows[row['id']] = row
            elif sec == 'edge':
                edges[row['edge']] = row
            if sec in ('key', 'root_base'):
                cls[row['id']] = row.get('class')
    return omega, base, edges, cls, base_rows


def fn_of(ptr):
    if ptr.startswith('/functions/'):
        return ptr.split('/')[2]
    return None


def load_ledger_rows():
    """Rows for request cards + domain functions, keyed (path, ptr)."""
    want_paths = set(REQUEST) | {'script/utility.lua'}
    rows = {}
    with open(LEDGER, encoding='utf-8') as stream:
        for line in stream:
            head = line[:100]
            if not any(p in head for p in want_paths):
                continue
            row = json.loads(line)
            fn = fn_of(row['ptr'])
            if row['path'] in REQUEST or (row['path'] == 'script/utility.lua'
                                          and fn in DOMAIN_FNS):
                rows[(row['path'], row['ptr'])] = row
    return rows


def universe_check(omega, base, rows):
    """Σ(每行开放实例) 必须与 Ω∪BASE 逐键吻合（判据守恒的输入侧闸）。"""
    seen = set()
    for row in rows.values():
        for inst in row['translation']:
            if inst['status'] in ('gap', 'unproven'):
                seen.add(inst['id'])
            elif inst['status'] in ('translated', 'not_applicable'):
                seen.add(inst['id'])
    missing = (omega | base) - seen
    if missing:
        raise ValueError(f'universe_mismatch: {len(missing)} e.g. '
                         f'{sorted(missing)[:2]}')
    return len(omega), len(base)
