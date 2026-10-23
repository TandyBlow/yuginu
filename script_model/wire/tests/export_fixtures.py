# -*- coding: utf-8 -*-
"""wire.export 测试夹具：临时 sqlite 库（schema 同 v2.sqlite3）与合成 CardScript。"""
import json
import os
import sqlite3

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, "..", "..", ".."))
_DB = os.path.join(_ROOT, "script_model", "_out", "v2.sqlite3")
_EVIDENCE = os.path.join(_ROOT, "docs", "tasks", "atom-contract-v2",
                         "runs", "20261023-destroy-08c", "bindings.csv")
_SHA = "a" * 64


def _duel(method):
    return {"node": "Call", "callee": {"node": "Field",
            "obj": {"node": "Name", "id": "Duel"}, "name": method}, "args": []}


def _step(expr, span=5):
    return {"node": "CallStep", "span": span, "expr": expr}


def _card(cid, functions=None, top_body=None, effects=None, status="complete",
          unexplained=None, fmt="2.0"):
    return {"node": "CardScript", "format_version": fmt, "card_id": cid,
            "kind": "card", "source": {"path": f"script/c{cid}.lua",
                                       "sha256": _SHA},
            "effects": effects or [], "functions": functions or {},
            "shared_slots": {}, "top_body": top_body or {}, "status": status,
            "unexplained_ids": unexplained or []}


def _make_db(path, rows):
    from ..export import DEFAULT_BUILD_ZIP_HASH
    if os.path.exists(path):
        os.remove(path)
    conn = sqlite3.connect(path)
    try:
        conn.execute("CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT)")
        conn.execute("CREATE TABLE v2_script (path TEXT PRIMARY KEY, "
                     "kind TEXT, status TEXT, sha256 TEXT, json TEXT)")
        conn.executemany("INSERT INTO meta VALUES (?,?)",
                         [("build_complete", "1"),
                          ("build_zip_hash", DEFAULT_BUILD_ZIP_HASH)])
        conn.executemany("INSERT INTO v2_script VALUES (?,?,?,?,?)", rows)
        conn.commit()
    finally:
        conn.close()


def resolve_pointer(doc, pointer):
    """RFC 6901 解析：返回指针指向的原 JSON 节点。"""
    node = doc
    for token in pointer.split("/")[1:]:
        token = token.replace("~1", "/").replace("~0", "~")
        node = node[int(token)] if isinstance(node, list) else node[token]
    return node
