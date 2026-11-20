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


# 创建效果对象的**形态**：`Effect.CreateEffect(...)`、`x:Clone()`、`Effect.Clone(x)`。
# 形态不等于身份：`Group.CreateGroup()` 的返回值也能 `:Clone()`，`Unrelated.CreateEffect()`
# 也叫 CreateEffect。所以这里只回答「长得像创建」，真正认领由
# `closure_scope.proven_creation()` 沿源码绑定证明（见该函数说明）。
# `Effect.GlobalEffect()` 也是新建效果对象（公共库用它注册全局效果）。它不在冻结
# 合同的方法表里，但冻结总账已经给这类语句分配了 `O-REG` 实例，所以记录侧必须能建；
# 身份证明与 `CreateEffect` 同标准（接收者是未遮蔽的 `Effect`）。
CREATION_METHODS = ('CreateEffect', 'GlobalEffect', 'Clone')


def creation_form(value):
    """→ 'static'（`Effect.CreateEffect`/`Effect.Clone`）/ 'clone'（`x:Clone()`）/ None。

    只判形态，**不**判接收者是不是效果对象。
    """
    if not isinstance(value, dict):
        return None
    if value.get('node') == 'Invoke':
        return 'clone' if value.get('method') == 'Clone' else None
    callee = value.get('callee') or {}
    if (callee.get('name') or '').split('.')[-1] not in CREATION_METHODS:
        return None
    obj = callee.get('obj') or {}
    if callee.get('name') == 'CreateEffect' and not obj:
        return 'static'
    if obj.get('node') == 'Name' and obj.get('id') == 'Effect':
        return 'static'
    return None


# 旧名保留：只表示「形态像创建」，不代表已证明是效果对象。
def is_creation(value):
    return creation_form(value) is not None


def creation_ptr(path, fn_name, var):
    """Ptr of LocalAssign binding var ← 已证明的效果创建调用（顶层语句）。"""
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
