# -*- coding: utf-8 -*-
"""run — ①全池编排：解码+解析（计时）→ 结构分析（计时）→ 入库 → 聚合。

计时口径：
- parse_seconds：解码 + luaparser AST 解析的累计耗时（worker 内分段实测求和）。
- analyze_seconds：结构遍历 + Set* 三类分类的累计耗时。
- wall_seconds：run_inventory 总墙钟。多进程 worker 返回分段耗时，主进程累加。
聚合口径：
- 求和类：calls/methods/set_class/slot/setvalue_param/ctrl/lifecycle 按 file 表
  stats_json 全量求和（只计 parse_ok=1 的行）。
- files_affected：关键结构在多少个解析成功文件中出现（>0 即计）。
- aux_used：各文件 aux.* 引用名并集（供 manifest 交叉核对）。
"""
import hashlib
import json
import time
import zipfile
from collections import Counter
from multiprocessing import Pool

from ..lua.parse import decode_source
from ..lua.parse import parse_source
from .walk import walk_file


def _worker(item):
    path, sha, data = item
    p_t = a_t = 0.0
    try:
        t0 = time.perf_counter()
        text, enc = decode_source(data)
        tree = parse_source(text)
        p_t = time.perf_counter() - t0
        t0 = time.perf_counter()
        stats = walk_file(tree)
        a_t = time.perf_counter() - t0
        stats = {k: (dict(v) if isinstance(v, Counter) else v)
                 for k, v in stats.items()}
        return path, sha, enc, 1, None, json.dumps(stats, ensure_ascii=False), p_t, a_t
    except Exception as e:  # 解码/解析失败：带摘要入账，不静默
        kind = "DECODE" if isinstance(e, UnicodeDecodeError) else "PARSE"
        return path, sha, "", 0, f"{kind}: {type(e).__name__}: {str(e)[:160]}", None, p_t, a_t


def run_inventory(zip_path, conn, workers=8):
    zf = zipfile.ZipFile(zip_path)
    entries = [(i.filename, hashlib.sha256(zf.read(i)).hexdigest(), zf.read(i))
               for i in zf.infolist()
               if i.filename.endswith(".lua") and not i.filename.endswith("/")
               and i.filename.split("/")[-1][:1] == "c"]
    t0 = time.perf_counter()
    n = ok = 0
    p_sum = a_sum = 0.0
    if workers > 1:
        with Pool(workers) as pool:
            for row in pool.imap_unordered(_worker, entries, chunksize=32):
                path, sha, enc, okf, err, sj, p_t, a_t = row
                conn.execute("INSERT OR REPLACE INTO file VALUES(?,?,?,?,?,?)",
                             (path, sha, enc, okf, err, sj))
                n += 1
                ok += okf
                p_sum += p_t
                a_sum += a_t
    else:
        for item in entries:
            row = _worker(item)
            path, sha, enc, okf, err, sj, p_t, a_t = row
            conn.execute("INSERT OR REPLACE INTO file VALUES(?,?,?,?,?,?)",
                         (path, sha, enc, okf, err, sj))
            n += 1
            ok += okf
            p_sum += p_t
            a_sum += a_t
    conn.commit()
    wall = time.perf_counter() - t0
    meta = {"files": n, "parse_ok": ok, "parse_seconds": round(p_sum, 2),
            "analyze_seconds": round(a_sum, 2), "wall_seconds": round(wall, 2),
            "workers": workers}
    for k, v in meta.items():
        conn.execute("INSERT OR REPLACE INTO meta VALUES(?,?)", (k, str(v)))
    conn.commit()
    return meta


def aggregate(conn):
    """全池聚合 → dict（供产物生成）。"""
    agg = {
        "calls": Counter(), "methods": Counter(), "aux_used": Counter(),
        "set_class": Counter(), "setvalue_param": Counter(), "slot": Counter(),
        "ctrl": Counter(), "lifecycle": Counter(),
        "chk": Counter(), "func": Counter(),
        "files_affected": {k: 0 for k in (
            "Repeat", "Fornum", "Forin", "Goto", "Label", "While", "Break",
            "multi_return", "multi_assign", "multi_local", "vararg_use",
            "anon", "vararg_defs")},
    }
    _FA_SOURCES = (
        ("Repeat", "ctrl"), ("Fornum", "ctrl"), ("Forin", "ctrl"),
        ("Goto", "ctrl"), ("Label", "ctrl"), ("While", "ctrl"),
        ("Break", "ctrl"), ("multi_return", "ctrl"), ("multi_assign", "ctrl"),
        ("multi_local", "ctrl"), ("vararg_use", "ctrl"),
        ("anon", "func"), ("vararg_defs", "func"))
    n_files = 0
    for path, sha, enc, okf, err, stats in load_all(conn):
        if not okf or stats is None:
            continue
        n_files += 1
        for field in ("calls", "methods", "set_class", "setvalue_param",
                      "slot", "ctrl", "lifecycle", "chk", "func"):
            agg[field].update(stats.get(field, {}))
        for name in stats.get("aux", []):
            agg["aux_used"][name] += 1
        for k, src_name in _FA_SOURCES:
            if stats.get(src_name, {}).get(k, 0):
                agg["files_affected"][k] += 1
    agg["n_files"] = n_files
    return agg


def load_all(conn):
    import json as _j
    for path, sha, enc, okf, err, sj in conn.execute(
            "SELECT path,sha256,encoding,parse_ok,error,stats_json FROM file"):
        yield path, sha, enc, okf, err, _j.loads(sj) if sj else None
