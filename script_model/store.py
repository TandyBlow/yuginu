# -*- coding: utf-8 -*-
"""store — ①清点结果 SQLite 缓存（script_model/_out/inventory.sqlite3）。

表（schema v2）：
- file：每脚本一行。path/kind(card|lib)/sha256/encoding/parse_ok/error/stats_json。
- detail：可追溯明细行 (path, construct, key, line, extra)——来源位置到行号。
- meta：构建标量。build_zip_hash 记录所属构建；manifest/report 命令核对当前
  --zip 哈希与之一致才继续，防止报告与库错配（评审要求）。
隔离规则：inventory 启动时若 build_zip_hash 变化或文件集合变化，清空重建 file/detail。
"""
import json
import os
import sqlite3

SCHEMA_VERSION = "2"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS file(
  path TEXT PRIMARY KEY, kind TEXT, sha256 TEXT, encoding TEXT,
  parse_ok INTEGER, error TEXT, stats_json TEXT);
CREATE TABLE IF NOT EXISTS detail(
  path TEXT, construct TEXT, key TEXT, line INTEGER, extra TEXT);
CREATE INDEX IF NOT EXISTS idx_detail_path ON detail(path);
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT);
"""


def connect(db_path):
    parent = os.path.dirname(os.path.abspath(db_path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    fresh = not os.path.exists(db_path)
    conn = sqlite3.connect(db_path)
    conn.executescript(_SCHEMA)
    ver = get_meta(conn, "schema_version")
    if not fresh and ver != SCHEMA_VERSION:
        conn.executescript("DROP TABLE IF EXISTS file; DROP TABLE IF EXISTS detail;"
                           "DROP TABLE IF EXISTS meta;")
        conn.executescript(_SCHEMA)
    set_meta(conn, "schema_version", SCHEMA_VERSION)
    conn.commit()
    return conn


def begin_build(conn, zip_hash, paths):
    """构建隔离（v4）：**先持久化未完成标记并提交，再清库**——中断后
    build_complete 保持 0，报告命令一律拒绝（评审要求）。detail 整表随构建重建。
    """
    set_meta(conn, "build_complete", "0")
    conn.commit()  # 未完成状态先落库：任何中断都停留在"未完成"
    old_hash = get_meta(conn, "build_zip_hash")
    old_paths = {r[0] for r in conn.execute("SELECT path FROM file")}
    if old_hash != zip_hash or old_paths - set(paths):
        conn.executescript("DELETE FROM file;")
    conn.executescript("DELETE FROM detail;")
    set_meta(conn, "build_zip_hash", zip_hash)
    conn.commit()


def insert_file(conn, path, kind, sha256, encoding, parse_ok, error, stats_json):
    conn.execute("INSERT OR REPLACE INTO file VALUES(?,?,?,?,?,?,?)",
                 (path, kind, sha256, encoding, int(parse_ok), error, stats_json))


def insert_details(conn, path, rows):
    conn.executemany(
        "INSERT INTO detail VALUES(?,?,?,?,?)",
        [(path, c, k, ln, x) for c, k, ln, x in rows])


def set_meta(conn, key, value):
    conn.execute("INSERT OR REPLACE INTO meta VALUES(?,?)", (key, str(value)))


def get_meta(conn, key, default=None):
    row = conn.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
    return row[0] if row else default


def load_meta(conn):
    return dict(conn.execute("SELECT key,value FROM meta"))


def load_all(conn):
    """→ [(path, kind, parse_ok, error, stats_dict|None)]（按 path 排序，稳定输出）"""
    import json as _j
    out = []
    for path, kind, okf, err, sj in conn.execute(
            "SELECT path,kind,parse_ok,error,stats_json FROM file ORDER BY path"):
        out.append((path, kind, okf, err, _j.loads(sj) if sj else None))
    return out
