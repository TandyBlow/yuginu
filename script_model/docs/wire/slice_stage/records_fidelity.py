# -*- coding: utf-8 -*-
"""records_fidelity — O-FIDELITY 记录的独立复核（C11 之外的记录内容）。

用 `verify_closure_fidelity._scan`（自带 Lua/V2 扫描器，不导入生产）重算
`fidelity_report`，与交付记录逐字段比较；同时核对身份与证据 SHA。
"""
import hashlib
import pathlib
import sys

DOCS = pathlib.Path(__file__).resolve().parents[1]
if str(DOCS) not in sys.path:
    sys.path.insert(0, str(DOCS))

from verify_closure_fidelity import _scan  # noqa: E402
from verify_closure_scan import read_zip_lua  # noqa: E402


def _fail(path, record, detail):
    return {'path': path, 'id': record.get('id'), 'obligation': 'O-FIDELITY',
            'status': 'differs', 'detail': detail}


def check_record(path, record):
    reps = record.get('representations') or []
    if len(reps) != 1 or reps[0].get('kind') != 'fidelity_report':
        return _fail(path, record, 'representation')
    payload = reps[0].get('payload') or {}
    try:
        src = read_zip_lua(path)
    except (KeyError, OSError):
        return _fail(path, record, 'source_missing')
    sha = hashlib.sha256(src.encode('utf-8')).hexdigest()
    evidence = record.get('evidence') or {}
    if evidence.get('source_ptr') != '/source':
        return _fail(path, record, 'evidence_ptr')
    if evidence.get('source_sha256') != sha:
        return _fail(path, record, 'evidence_sha')
    identity = reps[0].get('identity') or {}
    if identity.get('script_sha256') != sha:
        return _fail(path, record, 'identity_sha')
    _names, _lua, _v2, want = _scan(path, src)
    if want is None:
        return _fail(path, record, 'source_not_representable')
    if payload != want:
        return _fail(path, record, 'payload')
    return {'path': path, 'id': record.get('id'),
            'obligation': 'O-FIDELITY', 'status': 'agrees'}
