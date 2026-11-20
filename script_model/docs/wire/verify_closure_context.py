# -*- coding: utf-8 -*-
"""verify_closure_context — 核验器共用输入（冻结合同/roster/V2/总账/v8）。

零生产导入：只读冻结文件与数据库；重输入按进程缓存，供四个入口重复使用。
"""
import hashlib
import json
import pathlib
import sqlite3
import zipfile

HERE = pathlib.Path(__file__).resolve().parent
CONTRACT = HERE / 'closure_contract'
ROOT = HERE.parents[1]
LEDGER_CANDIDATES = (
    ROOT / '_out/completeness_fix_f40264b/node_ledger.jsonl',
    ROOT / '_out/completeness_final/node_ledger.jsonl')
DB = ROOT / '_out/v2.sqlite3'
ZIP = pathlib.Path('D:/software/MDPro3/Data/script.zip')
V8 = HERE / 'export_v8/atoms.jsonl'
REQUEST = [f'script/c{n}.lua' for n in
           (11125718, 18724123, 64342551, 26439287, 68018709, 18325492,
            64892035, 16229315)]
DOMAIN_PATH = 'script/utility.lua'
_cache = {}


def load_json(path):
    return json.loads(pathlib.Path(path).read_text(encoding='utf-8'))


def jsonl(path):
    return [json.loads(line) for line in pathlib.Path(path).read_text(
        encoding='utf-8').splitlines() if line]


def _zip():
    if 'zip' not in _cache:
        _cache['zip'] = zipfile.ZipFile(ZIP)
    return _cache['zip']


def sha_of(path):
    cache = _cache.setdefault('sha', {})
    if path not in cache:
        src = _zip().read(path).decode('utf-8')
        cache[path] = hashlib.sha256(src.encode('utf-8')).hexdigest()
    return cache[path]


def doc_at(path):
    cache = _cache.setdefault('docs', {})
    if path not in cache:
        con = sqlite3.connect(f'file:{DB}?mode=ro', uri=True)
        row = con.execute('SELECT json FROM v2_script WHERE path=?',
                          (path,)).fetchone()
        con.close()
        cache[path] = json.loads(row[0]) if row else None
    return cache[path]


def file_sha(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest()


def resolve_ledger():
    """按声明目录的 manifest SHA 定位总账（只接受逐字节相同的副本）。"""
    if 'ledger' not in _cache:
        pin = load_json(LEDGER_CANDIDATES[0].parent
                        / 'artifact_manifest.json')['node_ledger.jsonl']
        for cand in LEDGER_CANDIDATES:
            if cand.is_file() and file_sha(cand) == pin:
                _cache['ledger'] = cand
                break
        else:
            raise SystemExit('ledger_artifact_missing')
    return _cache['ledger']


def ledger_rows():
    if 'rows' not in _cache:
        wanted = set(REQUEST) | {DOMAIN_PATH}
        rows = {}
        with open(resolve_ledger(), encoding='utf-8') as stream:
            for line in stream:
                head = line[:100]
                if not any(p in head for p in wanted):
                    continue
                row = json.loads(line)
                rows[(row['path'], row['ptr'])] = row
        _cache['rows'] = rows
    return _cache['rows']


def contract():
    if 'contract' not in _cache:
        criteria = load_json(CONTRACT / 'criteria.json')
        prim = load_json(CONTRACT / 'primitive_contract.json')
        fields = load_json(CONTRACT / 'field_contract.json')
        roster = jsonl(CONTRACT / 'domain_roster.jsonl')
        omega = {r['id'] for r in roster if r.get('section') == 'key'}
        base = {r['id']: r for r in roster if r.get('section') == 'root_base'}
        edges = {r['edge']: r for r in roster if r.get('section') == 'edge'}
        prim_by_id = {e['id']: e for sec in
                      ('engine_endpoints', 'lib_domain_functions',
                       'lib_refs_non_domain', 'lua_std_primitives')
                      for e in prim.get(sec, [])}
        _cache['contract'] = {
            'criteria': criteria, 'prim': prim, 'fields': fields,
            'omega': omega, 'base': base, 'edges': edges,
            'prim_by_id': prim_by_id,
            'domains': {k.split('#')[1].split('/')[2] for k in omega
                        if k.startswith(DOMAIN_PATH + '#')},
            'codes': {(e['effect_type'], e['code']): e['class']
                      for e in criteria['code_roster']},
            'rules': {r['id'] for r in criteria['identity_rules_v2']},
            'exemptions': {e['basis_id']: e for e in criteria['exemptions']},
            'versions': {'criteria': criteria['version'],
                         'primitives': prim['version'],
                         'fields': fields['version'],
                         'roster_sha256': hashlib.sha256(
                             (CONTRACT / 'domain_roster.jsonl').read_bytes()
                         ).hexdigest()},
            'atoms': {(a['path'], a['site']): a for a in jsonl(V8)}}
    return _cache['contract']
