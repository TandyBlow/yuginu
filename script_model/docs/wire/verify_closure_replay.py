# -*- coding: utf-8 -*-
"""verify_closure_replay — 逐记录回放源/载荷/依赖闭包（零生产导入）。

每条记录独立复核：id∈Ω、source_ptr 在 V2 解析且正文 SHA 对账、载荷由
payloads 模块按义务独立重推并逐字段比对、deps 目标（实例/域/原语）闭合。
exit 0=全部成立。
"""
import hashlib
import json
import pathlib
import sqlite3
import sys
import zipfile

HERE = pathlib.Path(__file__).resolve().parent
CONTRACT = HERE / 'closure_contract'
LEDGER_CANDIDATES = (
    HERE.parents[1] / '_out/completeness_fix_f40264b/node_ledger.jsonl',
    HERE.parents[1] / '_out/completeness_final/node_ledger.jsonl')
DB = HERE.parents[1] / '_out/v2.sqlite3'
ZIP = pathlib.Path('D:/software/MDPro3/Data/script.zip')
V8 = HERE / 'export_v8/atoms.jsonl'
REQUEST = [f'script/c{n}.lua' for n in
           (11125718, 18724123, 64342551, 26439287, 68018709, 18325492,
            64892035, 16229315)]
sys.path.insert(0, str(HERE))

import verify_closure_payloads as payloads  # noqa: E402

_docs, _sha, _zip = {}, {}, None


def jsonl(path):
    return [json.loads(line) for line in pathlib.Path(path).read_text(
        encoding='utf-8').splitlines() if line]


def load_json(name):
    return json.loads((CONTRACT / name).read_text(encoding='utf-8'))


def doc(path):
    if path not in _docs:
        con = sqlite3.connect(f'file:{DB}?mode=ro', uri=True)
        row = con.execute('SELECT json FROM v2_script WHERE path=?',
                          (path,)).fetchone()
        con.close()
        _docs[path] = json.loads(row[0]) if row else None
    return _docs[path]


def sha_of(path):
    global _zip
    if _zip is None:
        _zip = zipfile.ZipFile(ZIP)
    if path not in _sha:
        _sha[path] = hashlib.sha256(
            _zip.read(path).decode('utf-8').encode('utf-8')).hexdigest()
    return _sha[path]


def resolve_ledger():
    """按声明目录的 manifest SHA 定位总账（只接受逐字节相同的副本）。"""
    manifest = LEDGER_CANDIDATES[0].parent / 'artifact_manifest.json'
    pin = json.loads(manifest.read_text(encoding='utf-8'))['node_ledger.jsonl']
    for cand in LEDGER_CANDIDATES:
        if not cand.is_file():
            continue
        digest = hashlib.sha256()
        with open(cand, 'rb') as stream:
            for chunk in iter(lambda: stream.read(1 << 20), b''):
                digest.update(chunk)
        if digest.hexdigest() == pin:
            return cand
    raise SystemExit('ledger_artifact_missing')


def ledger_rows():
    wanted = set(REQUEST) | {'script/utility.lua'}
    rows = {}
    with open(resolve_ledger(), encoding='utf-8') as stream:
        for line in stream:
            head = line[:100]
            if not any(p in head for p in wanted):
                continue
            row = json.loads(line)
            rows[(row['path'], row['ptr'])] = row
    return rows


def context(payloads_file):
    criteria = load_json('criteria.json')
    prim = load_json('primitive_contract.json')
    roster = jsonl(CONTRACT / 'domain_roster.jsonl')
    omega = {r['id'] for r in roster if r.get('section') == 'key'}
    domains = {k.split('#')[1].split('/')[2] for k in omega
               if k.startswith('script/utility.lua#')}
    ids = {e['id'] for sec in ('engine_endpoints', 'lib_domain_functions',
                               'lib_refs_non_domain', 'lua_std_primitives')
           for e in prim.get(sec, [])}
    atoms = {(a['path'], a['site']): a for a in jsonl(V8)}
    return {'omega': omega, 'domains': domains, 'primitive_ids': ids,
            'codes': {(e['effect_type'], e['code']): e['class']
                      for e in criteria['code_roster']},
            'rules': {r['id'] for r in criteria['identity_rules_v2']},
            'v8': atoms, 'rows': ledger_rows(), 'payloads': payloads_file}


def record_ctx(rec, base):
    path, ptr = rec['id'].split('#')[0], rec['id'].split('#')[1]
    ctx = dict(base)
    ctx.update({'record': rec, 'path': path, 'ptr': ptr, 'doc': doc(path),
                'fn': ptr.split('/')[2] if ptr.startswith('/functions/')
                else None, 'node': None, 'row': base['rows'].get((path, ptr)),
                'sha_of': sha_of, 'doc_at': doc})
    ctx['node'] = payloads.try_resolve(ctx['doc'], ptr) \
        if ctx['doc'] else None
    return ctx


def check_deps(rec, ctx, dom_status, claimed):
    for dep in rec.get('deps') or []:
        kind = dep.get('kind')
        if kind == 'instance':
            if dep.get('key') not in ctx['omega']:
                return f'dep_out_of_omega@{rec["id"]}'
            if dep.get('key') not in claimed:
                return f'dep_open@{rec["id"]}'
        elif kind == 'function_domain':
            if dep.get('domain_ref', {}).get('domain_id') not in \
                    ctx['domains']:
                return f'dep_domain_unknown@{rec["id"]}'
            if dom_status.get(dep['domain_ref']['domain_id']) != 'closed':
                return f'dep_domain_open@{rec["id"]}'
        elif kind == 'primitive':
            if dep.get('primitive_id') not in ctx['primitive_ids']:
                return f'dep_primitive_unknown@{rec["id"]}'
        else:
            return f'dep_kind@{rec["id"]}'
    return None


def main(out_dir, base=None):
    out = pathlib.Path(out_dir)
    records = jsonl(out / 'closure_records.jsonl')
    cards = jsonl(out / 'closure_cards.jsonl')
    base = base or context(payloads)
    from verify_closure_contract import validate
    failures = list(validate(out_dir))
    failures.extend(record_failures(records, cards, base))
    print(f'replay: records={len(records)} failures={len(failures)} '
          f'sample={failures[:5]}')
    return 1 if failures else 0


def record_failures(records, cards, base):
    claimed = {r['id'] for r in records}
    dom_status = {c['domain_id']: c['translation_status']
                  for c in cards if c['scope'] == 'domain'}
    failures = []
    for rec in records:
        rid = rec['id']
        if rid not in base['omega']:
            failures.append(f'id_not_in_omega@{rid}')
            continue
        ctx = record_ctx(rec, base)
        if ctx['node'] is None:
            failures.append(f'unresolvable_source@{rid}')
            continue
        if rec['evidence']['source_ptr'] != ctx['ptr']:
            failures.append(f'evidence_ptr@{rid}')
        if rec['evidence']['source_sha256'] != sha_of(ctx['path']):
            failures.append(f'evidence_sha@{rid}')
        refs = rec.get('evidence', {}).get('target_refs')
        if refs is None:
            failures.append(f'evidence_target_refs@{rid}')
        for ref in refs or []:
            if payloads.try_resolve(doc(ref.get('path')),
                                  ref.get('ptr')) is None:
                failures.append(f'target_ref_ptr@{rid}')
            if ref.get('sha256') != sha_of(ref.get('path')):
                failures.append(f'target_ref_sha@{rid}')
        bad = check_deps(rec, ctx, dom_status, claimed)
        if bad:
            failures.append(bad)
        for rep in rec['representations']:
            ident = rep.get('identity') or {}
            if rep.get('artifact') == 'closure' and (
                    ident.get('path') != ctx['path']
                    or ident.get('script_sha256') != sha_of(ctx['path'])):
                failures.append(f'identity_object@{rid}')
            reason = payloads.check(rep['kind'], rep.get('payload') or {}, ctx)
            if reason:
                failures.append(f'{reason}@{rid}')
    return failures


if __name__ == '__main__':
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else
                  HERE.parents[1] / '_out/closure_pilot_p1'))
