# -*- coding: utf-8 -*-
"""closure_v2 — V2 文档访问：按 path 缓存、RFC6901 解析、函数语境。"""
import json
import sqlite3
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
DB = ROOT / 'script_model/_out/v2.sqlite3'
_cache = {}
_con = None


def doc(path):
    global _con
    if path not in _cache:
        if _con is None:
            _con = sqlite3.connect(str(DB))
        row = _con.execute('SELECT json FROM v2_script WHERE path=?',
                           (path,)).fetchone()
        _cache[path] = json.loads(row[0]) if row else None
    return _cache[path]


def node_at(doc_obj, ptr):
    cur = doc_obj
    for tok in ptr.lstrip('/').split('/'):
        tok = tok.replace('~1', '/').replace('~0', '~')
        cur = cur[int(tok)] if isinstance(cur, list) else cur[tok]
    return cur


def try_node(path, ptr):
    try:
        return node_at(doc(path), ptr)
    except (KeyError, IndexError, TypeError, ValueError):
        return None


def fn_ctx(path, ptr):
    name = ptr.split('/')[2] if ptr.startswith('/functions/') else None
    if name is None or name not in (doc(path) or {}).get('functions', {}):
        return None
    fndef = doc(path)['functions'][name]
    return {'name': name, 'params': fndef.get('params', []),
            'role': fndef.get('role'), 'def': fndef}


def creation_ptr(path, fn_name, var):
    """Ptr of LocalAssign binding var ← Effect.CreateEffect(...) in fn."""
    ctx = fn_ctx(path, f'/functions/{fn_name}')
    if ctx is None:
        return None
    body = ctx['def'].get('body', {})
    for i, stmt in enumerate(body.get('body', [])):
        if stmt.get('node') != 'LocalAssign':
            continue
        targets = [t.get('id') for t in stmt.get('targets', [])
                   if isinstance(t, dict)]
        values = stmt.get('values', [])
        if var in targets and values \
                and values[0].get('callee', {}).get('name') == 'CreateEffect':
            return f'/functions/{fn_name}/body/body/{i}/values/0'
    return None
