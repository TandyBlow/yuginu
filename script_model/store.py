# -*- coding: utf-8 -*-
"""store — ①清点结果的 SQLite 缓存（script_model/_out/inventory.sqlite3）。

表：
- file：每脚本一行。path/sha256/encoding/parse_ok/error/stats_json。
- meta：计时与清单等标量（key/value）。
失败不静默：parse_ok=0 的行必带 error 摘要；报告阶段逐行列出。
"""
import json
import sqlite3

_SCHEMA = """
CREATE TABLE IF NOT EXISTS file(
  path TEXT PRIMARY KEY, sha256 TEXT, encoding TEXT,
  parse_ok INTEGER, error TEXT, stats_json TEXT);
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT);
"""


def connect(db_path):
    import os
    parent = os.path.dirname(os.path.abspath(db_path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.executescript(_SCHEMA)
    return conn


def upsert_file(conn, path, sha256, encoding, parse_ok, error, stats):
    conn.execute(
        "INSERT OR REPLACE INTO file VALUES(?,?,?,?,?,?)",
        (path, sha256, encoding, int(parse_ok), error,
         json.dumps(stats, ensure_ascii=False) if stats else None))


def set_meta(conn, key, value):
    conn.execute("INSERT OR REPLACE INTO meta VALUES(?,?)", (key, str(value)))


def get_meta(conn, key, default=None):
    row = conn.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
    return row[0] if row else default


def load_files(conn):
    """→ [(path, sha256, encoding, parse_ok, error, stats_dict|None)]"""
    out = []
    for path, sha, enc, ok, err, sj in conn.execute(
            "SELECT path,sha256,encoding,parse_ok,error,stats_json FROM file"):
        out.append((path, sha, enc, ok, err, json.loads(sj) if sj else None))
    return out


def load_meta(conn):
    return dict(conn.execute("SELECT key,value FROM meta"))
