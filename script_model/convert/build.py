# -*- coding: utf-8 -*-
"""build — ③全池 V2 转换编排：数字卡（script/c<数字>.lua，kind=card）与
公共库（constant/utility/procedure，kind=lib）同池转换入库。

- 存储：独立 sqlite（默认 script_model/_out/v2.sqlite3），表 v2_script 一行
  一脚本（转换结果 JSON 全文 + status/unexplained/rt_det 计数 + 错误摘要）；
- 隔离与完成标记与 ① 同构：begin 先持久化未完成标记并提交，zip 哈希或文件
  集变化即清库；结束后 build_complete=1，报告命令据此与 zip 哈希放行
  （中断即拒绝，评审要求）；
- 分类：数字卡正则 script/c\d+\.lua（**不用 startswith("c")**——constant.lua
  同样以 c 开头）；其余仅收 LIB_FILES 三个公共库。
"""
import hashlib
import json
import re
import time
import zipfile
from multiprocessing import Pool

from ..lua.parse import decode_source
from .script import convert_source

LIB_FILES = ("script/constant.lua", "script/utility.lua",
             "script/procedure.lua")
_CARD = re.compile(r"script/c\d+\.lua")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS v2_script(
  path TEXT PRIMARY KEY, kind TEXT, sha256 TEXT, status TEXT,
  unexplained INTEGER, rt_det INTEGER, json TEXT, error TEXT,
  seconds REAL);
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT);
"""


def connect(db_path):
    import os
    import sqlite3
    parent = os.path.dirname(os.path.abspath(db_path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.executescript(_SCHEMA)
    conn.commit()
    return conn


def set_meta(conn, key, value):
    conn.execute("INSERT OR REPLACE INTO meta VALUES(?,?)", (key, str(value)))


def get_meta(conn, key, default=None):
    row = conn.execute("SELECT value FROM meta WHERE key=?",
                       (key,)).fetchone()
    return row[0] if row else default


def begin_build(conn, zip_hash, paths):
    """构建隔离：未完成标记先落库再清库（中断停留在未完成，报告拒绝）。"""
    set_meta(conn, "build_complete", "0")
    conn.commit()
    old_hash = get_meta(conn, "build_zip_hash")
    old_paths = {r[0] for r in conn.execute("SELECT path FROM v2_script")}
    if old_hash != zip_hash or old_paths - set(paths):
        conn.executescript("DELETE FROM v2_script;")
    set_meta(conn, "build_zip_hash", zip_hash)
    conn.commit()


def ensure_buildable(conn, zip_hash):
    """报告/消费命令放行条件：构建完成且 zip 哈希一致（防报告与库错配）。"""
    if get_meta(conn, "build_complete") != "1":
        raise SystemExit("v2 构建未完成（build_complete=0），先跑 convert")
    if get_meta(conn, "build_zip_hash") != zip_hash:
        raise SystemExit("v2 库的 build_zip_hash 与当前 --zip 不一致，拒绝")


def _worker(item):
    path, kind, sha, card_id, data, zip_hash, libs = item
    t0 = time.perf_counter()
    try:
        text, _ = decode_source(data)
        cs = convert_source(text, path=path, sha256=sha,
                            zip_sha256=zip_hash, card_id=card_id,
                            kind=kind, libs=libs)
        d = _json_of(cs)
        return (path, kind, sha, d.get("status"), len(d.get("unexplained_ids")
                                                    or []), _count_rt(d),
                json.dumps(d, ensure_ascii=False), None,
                time.perf_counter() - t0)
    except Exception as e:  # 转换失败：类型+摘要入账，不抛 traceback
        return (path, kind, sha, None, 0, 0, None,
                f"{type(e).__name__}: {str(e)[:160]}",
                time.perf_counter() - t0)


def _json_of(cs):
    from ..format.base import to_dict
    return to_dict(cs)


def _count_rt(d):
    n = 0

    def walk(x):
        nonlocal n
        if isinstance(x, dict):
            n += bool(x.get("rt_det"))
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)

    walk(d)
    return n


def collect_entries(zf):
    """数字卡（正则）+ 三个公共库 → (entries, skipped)；其余 .lua 记入
    skipped 不静默丢弃。entry = (path, kind, sha, card_id, data)。"""
    entries, skipped = [], []
    for i in zf.infolist():
        name = i.filename
        if not name.endswith(".lua") or name.endswith("/"):
            continue
        if _CARD.fullmatch(name):
            kind, cid = "card", int(name[8:-4])
        elif name in LIB_FILES:
            kind, cid = "lib", None
        else:
            skipped.append(name)
            continue
        data = zf.read(i)
        entries.append((name, kind, hashlib.sha256(data).hexdigest(), cid,
                        data))
    return entries, skipped


def run_build(zip_path, conn, workers=8):
    with open(zip_path, "rb") as f:
        zip_hash = hashlib.sha256(f.read()).hexdigest()
    with zipfile.ZipFile(zip_path) as zf:
        entries, skipped = collect_entries(zf)
    lib_shas = {p: s for p, k, s, cid, data in entries if k == "lib"}
    libs = [{"node": "LibRef", "name": p.split("/")[-1][:-4],
             "sha256": lib_shas[p]} for p in sorted(lib_shas)]
    items = [(p, k, s, cid, data, zip_hash, libs)
             for p, k, s, cid, data in entries]
    begin_build(conn, zip_hash, [e[0] for e in entries])
    set_meta(conn, "skipped_lua", json.dumps(skipped))
    t0 = time.perf_counter()
    stats = {"files": 0, "ok": 0, "fail": 0, "card": 0, "lib": 0,
             "partial": 0, "complete": 0, "unexplained": 0, "rt_det": 0}

    def _absorb(row):
        path, kind, sha, status, n_un, n_rt, js, err, sec = row
        conn.execute("INSERT OR REPLACE INTO v2_script VALUES(?,?,?,?,?,?,?,?,?)",
                     (path, kind, sha, status, n_un, n_rt, js, err, sec))
        stats["files"] += 1
        stats["ok" if err is None else "fail"] += 1
        stats[kind] += 1
        if status == "partial":
            stats["partial"] += 1
        elif status == "complete":
            stats["complete"] += 1
        stats["unexplained"] += n_un
        stats["rt_det"] += n_rt

    if workers > 1:
        with Pool(workers) as pool:
            for row in pool.imap_unordered(_worker, items, chunksize=16):
                _absorb(row)
    else:
        for item in items:
            _absorb(_worker(item))
    conn.commit()
    wall = time.perf_counter() - t0
    for k, v in stats.items():
        set_meta(conn, k, v)
    set_meta(conn, "wall_seconds", round(wall, 2))
    set_meta(conn, "workers", workers)
    set_meta(conn, "build_complete", "1")
    conn.commit()
    stats["wall_seconds"] = round(wall, 2)
    return stats


def load_report_rows(conn):
    """→ [(path, kind, status, unexplained, rt_det, error)]（path 序）。"""
    return list(conn.execute(
        "SELECT path,kind,status,unexplained,rt_det,error FROM v2_script"
        " ORDER BY path"))
