# -*- coding: utf-8 -*-
"""consume.gate — 消费前基线闸门（契约 §1）：错配停止验收，不用旧库顶替。

- check_meta：build_complete=1、zip 哈希、files/card/lib 计数、rt_det 总数
  （③ meta，与 _count_rt 同口径：JSON 节点出现次数）；
- scan_pool：全池一遍重数 rt_det、unresolved_register（D1 要求 0）、
  format_version=2.0 与三库 source 哈希（R1/D1/L14 证据，数字当次生成）；
  错配逐项列出，不静默放行。
"""
import json

LIB_PATHS = ("script/constant.lua", "script/procedure.lua",
             "script/utility.lua")


def check_meta(conn, baseline):
    """快速闸门：meta 键值与 baseline.json 对表 → 不符项列表。"""
    meta = dict(conn.execute("select key, value from meta"))
    want = [
        ("build_zip_hash", baseline.get("zip_sha256")),
        ("files", str(baseline.get("files"))),
        ("card", str(baseline.get("card"))),
        ("lib", str(baseline.get("lib"))),
        ("rt_det", str(baseline.get("rt_det_json_occurrences"))),
    ]
    bad = []
    if meta.get("build_complete") != "1":
        bad.append(f"build_complete={meta.get('build_complete')} != 1（构建未收口）")
    for key, val in want:
        if meta.get(key) != val:
            bad.append(f"{key}={meta.get(key)!r} != {val!r}")
    return bad


def scan_pool(conn, baseline):
    """全池单遍：rt_det/unresolved_register/format_version/库哈希。"""
    rt = unres = 0
    bad_version, libs = [], {}
    for path, kind, blob in conn.execute(
            "select path, kind, json from v2_script"):
        d = json.loads(blob)
        if d.get("format_version") != "2.0":
            bad_version.append(path)
        if kind == "lib":
            libs[path] = (d.get("source") or {}).get("sha256", "")
        rt += _count_rt(d)
        for e in d.get("effects", []):
            u = e.get("unexplained") or {}
            if u.get("code") == "unresolved_register":
                unres += 1
    checks = [
        ("rt_det_json_occurrences", rt,
         baseline.get("rt_det_json_occurrences")),
        ("unresolved_register", unres, 0),
        ("lib_sha256", libs, baseline.get("libs_sha256")),
    ]
    bad = [f"{name}={got!r} != {want!r}" for name, got, want in checks
           if got != want]
    if bad_version:
        bad.append(f"format_version!=2.0: {len(bad_version)} 个脚本")
    return {"rt_det": rt, "unresolved_register": unres, "bad": bad,
            "bad_version": bad_version[:10], "lib_sha256": libs}


def _count_rt(d):
    """与③ build._count_rt 同口径：rt_det 为真的 JSON 节点出现次数。"""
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
