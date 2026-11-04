# -*- coding: utf-8 -*-
"""wire.gate — 导出输入闸门：只读打开、库身份、表结构与选集校验。

失败策略：任一闸门不过 → run_export 返回 exit 2、零产物。
预期 build_zip_hash 防错库（自洽的另一版库同样拒绝）。
"""
import pathlib
import sqlite3

EXPECTED_FORMAT_VERSION = "2.0"
DEFAULT_BUILD_ZIP_HASH = \
    "daeb84794eb19d3191d24ae657e980445f76fa823cb07b2855a15c04214b39ef"


def sanitize(text, secrets):
    """错误摘要清洗库/输出绝对路径并截断（确定性要求）。"""
    for raw, tag in secrets:
        text = text.replace(raw, tag)
    return text[:300]


def load_rows(db_path, cards, expect_zip):
    """闸门 + 选集行。返回 (rows|None, meta, 失败原因|None)。"""
    if not pathlib.Path(db_path).is_file():
        return None, {}, "db_missing"
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        meta = dict(conn.execute("SELECT key, value FROM meta"))
        tables = {r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        if not {"meta", "v2_script"} <= tables:
            return None, meta, "missing_tables"
        if str(meta.get("build_complete")) != "1":
            return None, meta, "build_incomplete"
        if expect_zip and meta.get("build_zip_hash") != expect_zip:
            return None, meta, "build_zip_hash_mismatch"
        rows = conn.execute("SELECT path, kind, status, sha256, json "
                            "FROM v2_script ORDER BY path").fetchall()
    finally:
        conn.close()
    if not rows:
        return None, meta, "empty_selection"
    if cards is not None:
        wanted = {f"script/c{int(c)}.lua" for c in cards}
        missing = sorted(wanted - {r[0] for r in rows})
        if missing:
            return None, meta, ("cards_not_found", missing[:5])
        rows = [r for r in rows if r[0] in wanted]
    return rows, meta, None
