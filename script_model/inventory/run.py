# -*- coding: utf-8 -*-
"""run — ①全池编排 v2：卡片脚本+公共库同池清点、构建隔离、明细入库。

入口口径（评审修正）：
- 卡片脚本：zip 内 c*.lua（kind=card）
- **公共库：script/utility.lua + script/procedure.lua 同样走 AST 清点**（kind=lib），
  控制流/函数形态/依赖进结构统计；报告分列输出后再汇总缺口
计时口径：parse_seconds=解码+AST 解析累计；analyze_seconds=结构遍历+分类累计
（均为 worker 分段跨进程累加，大于墙钟）；wall_seconds=清点段墙钟（Pool 消费
全程：并行 parse+分类+入库），不含 zip 读取/构建清空与报告生成——作业总耗时
另以调度器 Elapsed 为准。
隔离口径：begin_build 按 zip 哈希+文件集合清空旧输入（评审要求：重复运行不混数据）。
"""
import hashlib
import json
import re
import time
import zipfile
from collections import Counter
from multiprocessing import Pool

from ..lua.parse import decode_source, parse_source
from ..store import begin_build, get_meta, insert_details, insert_file, set_meta
from .walk import walk_file

LIB_FILES = ("script/constant.lua", "script/utility.lua",
             "script/procedure.lua")
_CARD = re.compile(r"script/c\d+\.lua")


def _worker(item):
    path, kind, sha, data = item
    p_t = a_t = 0.0
    try:
        t0 = time.perf_counter()
        text, enc = decode_source(data)
        tree = parse_source(text)
        p_t = time.perf_counter() - t0
        t0 = time.perf_counter()
        stats, detail = walk_file(tree)
        a_t = time.perf_counter() - t0
        stats = {k: (dict(v) if isinstance(v, Counter) else v)
                 for k, v in stats.items()}
        return (path, kind, sha, enc, 1, None,
                json.dumps(stats, ensure_ascii=False), detail, p_t, a_t)
    except Exception as e:  # 解码/解析失败：带摘要入账，不静默
        tag = "DECODE" if isinstance(e, UnicodeDecodeError) else "PARSE"
        return (path, kind, sha, "", 0,
                f"{tag}: {type(e).__name__}: {str(e)[:160]}", None, [], p_t, a_t)


def collect_entries(zf):
    """卡片脚本 c*.lua + 公共库，统一 → [(path, kind, sha, bytes)]"""
    entries = []
    for i in zf.infolist():
        name = i.filename
        base = name.split("/")[-1]
        if not name.endswith(".lua") or name.endswith("/"):
            continue
        data = zf.read(i)
        sha = hashlib.sha256(data).hexdigest()
        if _CARD.fullmatch(name):   # 正则而非 startswith("c")：
            entries.append((name, "card", sha, data))   # constant.lua 同以 c 开头
        elif name in LIB_FILES:
            entries.append((name, "lib", sha, data))
    return entries


def run_inventory(zip_path, conn, workers=8):
    zf = zipfile.ZipFile(zip_path)
    entries = collect_entries(zf)
    zip_hash = hashlib.sha256(open(zip_path, "rb").read()).hexdigest()
    begin_build(conn, zip_hash, [e[0] for e in entries])

    t0 = time.perf_counter()
    n = ok = n_card = 0
    p_sum = a_sum = 0.0

    def _absorb(row):
        nonlocal n, ok, n_card, p_sum, a_sum
        path, kind, sha, enc, okf, err, sj, detail, p_t, a_t = row
        insert_file(conn, path, kind, sha, enc, okf, err, sj)
        if detail:
            insert_details(conn, path, detail)
        n += 1
        ok += okf
        n_card += kind == "card"
        p_sum += p_t
        a_sum += a_t

    if workers > 1:
        with Pool(workers) as pool:
            for row in pool.imap_unordered(_worker, entries, chunksize=32):
                _absorb(row)
    else:
        for item in entries:
            _absorb(_worker(item))
    conn.commit()
    wall = time.perf_counter() - t0
    meta = {"files": n, "card_files": n_card, "lib_files": n - n_card,
            "parse_ok": ok, "parse_seconds": round(p_sum, 2),
            "analyze_seconds": round(a_sum, 2), "wall_seconds": round(wall, 2),
            "workers": workers}
    for k, v in meta.items():
        set_meta(conn, k, v)
    set_meta(conn, "zip_hash_short", zip_hash[:16])
    set_meta(conn, "build_complete", "1")  # 完成标记：报告命令的放行条件之一
    conn.commit()
    return meta


_AGG_FIELDS = ("calls", "methods", "aux_calls", "aux_refs", "set_class",
               "setvalue_param", "slot", "receiver_unknown", "ctrl",
               "lifecycle", "chk", "func")
_FA_SOURCES = (
    ("Repeat", "ctrl"), ("Fornum", "ctrl"), ("Forin", "ctrl"), ("Goto", "ctrl"),
    ("Label", "ctrl"), ("While", "ctrl"), ("Break", "ctrl"),
    ("multi_return", "ctrl"), ("multi_assign", "ctrl"), ("multi_local", "ctrl"),
    ("vararg_use", "ctrl"), ("anon", "func"), ("vararg_defs", "func"))


def aggregate(conn, kind=None):
    """kind=None 合并 card+lib；kind='card'/'lib' 分列（评审要求分列后汇总）。"""
    agg = {f: Counter() for f in _AGG_FIELDS}
    agg["aux_defs"] = set()
    agg["files_affected"] = {k: 0 for k, _ in _FA_SOURCES}
    n_files = 0
    for path, fkind, okf, err, stats in load_all(conn):
        if not okf or stats is None or (kind and fkind != kind):
            continue
        n_files += 1
        for f in _AGG_FIELDS:
            agg[f].update(stats.get(f, {}))
        agg["aux_defs"].update(map(tuple, stats.get("aux_defs", [])))
        for k, src in _FA_SOURCES:
            if stats.get(src, {}).get(k, 0):
                agg["files_affected"][k] += 1
    agg["aux_defs"] = sorted(agg["aux_defs"])
    agg["n_files"] = n_files
    return agg


def load_all(conn):
    """→ [(path, kind, parse_ok, error, stats_dict|None)]（path 序，稳定输出）"""
    import json as _j
    for path, kind, okf, err, sj in conn.execute(
            "SELECT path,kind,parse_ok,error,stats_json FROM file ORDER BY path"):
        yield path, kind, okf, err, _j.loads(sj) if sj else None


def build_zip_hash(conn):
    return get_meta(conn, "build_zip_hash")
