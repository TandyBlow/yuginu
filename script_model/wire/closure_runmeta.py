# -*- coding: utf-8 -*-
"""closure_runmeta — run.json 输入 SHA 闸与计数（稳定投影口径）。"""
import hashlib
import json
import pathlib
import sqlite3

from . import closure_inputs
from . import closure_v2

COMPLETENESS = closure_inputs.LEDGER.parent
ARTIFACTS = {'node_ledger_sha256': 'node_ledger.jsonl',
             'per_card_sha256': 'per_card.jsonl',
             'backlog_sha256': 'backlog.json',
             'coverage_sha256': 'coverage_matrix.json',
             'source_manifest_sha256': 'source_manifest.json'}
V8_ATOMS = closure_inputs.ROOT / 'script_model/docs/wire/export_v8/atoms.jsonl'
LUA_ZIP = pathlib.Path('D:/software/MDPro3/Data/script.zip')
BUILD_ZIP_HASH = \
    'daeb84794eb19d3191d24ae657e980445f76fa823cb07b2855a15c04214b39ef'


def write_jsonl(path, rows):
    """递归键序 JSONL（无行尾空行、末尾换行固定）。"""
    text = '\n'.join(json.dumps(row, ensure_ascii=False, sort_keys=True)
                     for row in rows)
    path.write_text(text + ('\n' if rows else ''), encoding='utf-8',
                    newline='\n')


def db_gate(expect=None):
    """库身份闸：build_complete + build_zip_hash 对账（不符=零产物）。"""
    db = str(closure_v2.DB)
    if not pathlib.Path(db).is_file():
        return 'db_missing'
    con = sqlite3.connect(f'file:{db}?mode=ro', uri=True)
    try:
        meta = dict(con.execute('SELECT key, value FROM meta'))
    finally:
        con.close()
    if str(meta.get('build_complete')) != '1':
        return 'build_incomplete'
    if expect and meta.get('build_zip_hash') != expect:
        return 'build_zip_hash_mismatch'
    if meta.get('build_zip_hash') != BUILD_ZIP_HASH:
        return 'build_zip_hash_mismatch'
    return None


def _sha(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest()


def inputs():
    """七件输入 SHA；冻结 zip 与 gate 常量对账（不符返回 None）。

    node_ledger 按声明 manifest 的 SHA 解析（允许逐字节相同的镜像路径），
    其余四件仍取声明目录；七件 SHA 内容与解析前的路径无关。
    """
    values = {key: _sha(COMPLETENESS / name)
              for key, name in sorted(ARTIFACTS.items())
              if key != 'node_ledger_sha256'}
    values['node_ledger_sha256'] = _sha(closure_inputs.resolve_ledger())
    values['v8_atoms_sha256'] = _sha(V8_ATOMS)
    values['lua_zip_sha256'] = _sha(LUA_ZIP)
    if values['lua_zip_sha256'] != BUILD_ZIP_HASH:
        return None
    values['source_db'] = {'declared_path': str(closure_v2.DB),
                           'sha256': _sha(closure_v2.DB),
                           'role': 'provenance-only'}
    return values


def counts(records, unclaimed, cards, omega, base_ids):
    """分母取冻结 roster（请求义务全集 + R_base 条数），分子按实际交付统计。"""
    roots = [c for c in cards if c['scope'] == 'root']
    domains = [c for c in cards if c['scope'] == 'domain']
    base = [v for c in roots for v in c['base_verified']]
    root_keys = [k for k in omega if not k.startswith('script/utility.lua#')]
    return {'root_cards': len(roots),
            'root_total': len(root_keys) + len(base_ids),
            'root_open': len(root_keys),
            'root_base': len(base_ids),
            'domain_keys': len(omega) - len(root_keys),
            'claimed': len(records),
            'unclaimed': len(unclaimed),
            'base_pass': sum(1 for v in base if v['verdict'] == 'pass'),
            'base_fail': sum(1 for v in base if v['verdict'] != 'pass'),
            'cards_closed': sum(1 for c in roots
                                if c['translation_status'] == 'closed'),
            'cards_gap_listed': sum(1 for c in roots
                                    if c['translation_status'] == 'gap_listed'),
            'cards_audit_failed': sum(1 for c in roots
                                      if c['translation_status']
                                      == 'audit_failed'),
            'domains_closed': sum(1 for d in domains
                                  if d['translation_status'] == 'closed'),
            'domains_open': sum(1 for d in domains
                                if d['translation_status'] != 'closed')}


def build(records, unclaimed, cards, omega, base_ids, versions, inputs_sha):
    return {'schema': 'closure-run-v1',
            'request': list(closure_inputs.REQUEST),
            'contract_versions': versions,
            'counts': counts(records, unclaimed, cards, omega, base_ids),
            'inputs': inputs_sha,
            'exit_code': 0}


def write(out, payload):
    (out / 'closure_run.json').write_text(
        json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=1)
        + '\n', encoding='utf-8', newline='\n')
