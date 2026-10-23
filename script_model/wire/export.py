# -*- coding: utf-8 -*-
"""wire.export — 全池原子导出：一条命令产出 atoms/gaps/coverage/run 四件。

- 库级闸门：只读打开、存在性、meta.build_complete、表结构、预期
  build_zip_hash、选集非空且全部存在——任一失败非零退出、零产物；
- 逐行校验：JSON 解析、format_version、行哈希与 json.source.sha256 一致；
  解析/哈希失败记 per-card error 后继续（结尾非零退出，产物照交）；
  format_version 缺失/不支持属版本失败策略——拒绝交付（非零、零产物）；
- 状态优先级 error > v2_partial > gaps_detected > ok_records > ok_empty
  （ok_records=有原子且无已检测缺口；ok_empty=原子与缺口全零且 v2 complete）；
- 确定性：atoms/gaps/coverage 三件无时间戳/耗时/路径；运行信息只入 run.json；
  错误摘要清洗库与输出路径；全池 13,224 = 13,221 卡 + 3 库，
  子集模式 = 精确选中卡（不含库）。
"""
import json
import sqlite3
from .context import annotate, effect_refs
from .ledger import build_coverage
from .map import map_script
from .sites import WIRED_METHODS, classify, scan_sources

EXPECTED_FORMAT_VERSION = "2.0"
DEFAULT_BUILD_ZIP_HASH = \
    "daeb84794eb19d3191d24ae657e980445f76fa823cb07b2855a15c04214b39ef"
_ATOM_METHOD = {"LP_RECOVER": "Recover", "DESTROY": "Destroy",
                "SEARCH": "SendtoHand"}


def _sanitize(text, secrets):
    for raw, tag in secrets:
        text = text.replace(raw, tag)
    return text[:300]


def _load_rows(conn, cards, expect_zip):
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
    if cards is not None:
        wanted = {f"script/c{int(c)}.lua" for c in cards}
        missing = sorted(wanted - {r[0] for r in rows})
        if missing:
            return None, meta, ("cards_not_found", missing[:5])
        rows = [r for r in rows if r[0] in wanted]
    return rows, meta, None


def _export_row(row, secrets):
    """一行 v2_script → (per_card 基础信息, atoms, gaps, version_ok)。"""
    path, kind, v2_status, sha, blob = row
    errors, gaps, atoms = [], [], []
    version_ok = True
    try:
        script = json.loads(blob)
    except ValueError as exc:
        errors.append(_sanitize(str(exc), secrets))
    else:
        fmt = script.get("format_version")
        version_ok = fmt == EXPECTED_FORMAT_VERSION
        if not version_ok:
            errors.append(f"format_version:{fmt!r}")
        elif (script.get("source") or {}).get("sha256") != sha:
            errors.append("source_sha_mismatch")
    if errors:
        for message in errors:
            gaps.append({"card_id": None, "source_kind": kind, "path": path,
                         "gap_kind": "error",
                         "detail": {"exception": message}})
        return {"source_kind": kind, "path": path, "v2_status": v2_status,
                "errors": errors}, atoms, gaps, version_ok
    cid = script.get("card_id")
    refs = effect_refs(script)
    for record in map_script(script):
        record["source_kind"] = kind
        record["script_sha256"] = sha
        annotate(record, refs)
        atoms.append(record)
    sites = scan_sources(script)
    _cls, uncovered, record_sites = classify(script, sites)
    for record in atoms:
        key = (record.get("function"), record.get("span"),
               _ATOM_METHOD[record["atom_type"]])
        paths = record_sites.get(key, [])
        record["site"] = paths.pop(0) if paths else None
    for site in uncovered:
        gaps.append({"card_id": cid, "source_kind": kind, "path": path,
                     "gap_kind": "uncovered_wired_site", "site": site["path"],
                     "function": site["fname"],
                     "detail": {"method": site["method"],
                                "form": site["form"]}})
    for site in sites:
        if site["method"] not in WIRED_METHODS:
            gaps.append({"card_id": cid, "source_kind": kind, "path": path,
                         "gap_kind": "unsupported_call", "site": site["path"],
                         "function": site["fname"],
                         "detail": {"method": site["method"],
                                    "form": site["form"]}})
    for uid in script.get("unexplained_ids") or []:
        gaps.append({"card_id": cid, "source_kind": kind, "path": path,
                     "gap_kind": "unexplained_construct",
                     "detail": {"unexplained_id": uid}})
    card = {"card_id": cid, "source_kind": kind, "path": path,
            "v2_status": v2_status, "errors": []}
    return card, atoms, gaps, version_ok


def _finalize(card, n_atoms, n_gaps):
    if card.get("errors"):
        status = "error"
    elif card.get("v2_status") == "partial":
        status = "v2_partial"
    elif n_gaps:
        status = "gaps_detected"
    elif n_atoms:
        status = "ok_records"
    else:
        status = "ok_empty"
    return {"card_id": card.get("card_id"), "source_kind": card["source_kind"],
            "path": card["path"], "status": status,
            "n_atoms": n_atoms, "n_gaps": n_gaps}


def run_export(db, out, cards=None, expect_zip=DEFAULT_BUILD_ZIP_HASH,
               evidence=None):
    """返回退出码；三件语义产物确定性地写入 out，run.json 单独。

    退出码：0=闸门全过且零 per-card error；1=产物已交付但存在 error 行；
    2=闸门/版本失败策略——非零、零产物。"""
    import pathlib
    import time
    started = time.time()
    out = pathlib.Path(out)
    secrets = [(str(db), "<db>"), (str(out), "<out>")]
    if cards is not None and len(cards) == 0:
        return 2, "empty_selection"
    if not pathlib.Path(db).is_file():
        return 2, "db_missing"
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        rows, meta, gate = _load_rows(conn, cards, expect_zip)
    finally:
        conn.close()
    if gate:
        return 2, gate if isinstance(gate, str) else gate[0]
    per_card, atoms, gaps = [], [], []
    version_ok = True
    for row in rows:
        card, row_atoms, row_gaps, vok = _export_row(row, secrets)
        version_ok = version_ok and vok
        per_card.append(_finalize(card, len(row_atoms), len(row_gaps)))
        atoms.extend(row_atoms)
        gaps.extend(row_gaps)
    if not version_ok:
        return 2, "format_version_policy"
    selected = None if cards is None else {int(c) for c in cards}
    coverage = build_coverage(meta, per_card, atoms, gaps, evidence=evidence,
                              selected_cards=selected)
    out.mkdir(parents=True, exist_ok=True)
    _dump(out / "atoms.jsonl", atoms)
    _dump(out / "gaps.jsonl", gaps)
    (out / "coverage.json").write_text(
        json.dumps(coverage, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8")
    exit_code = 0 if all(r["status"] != "error" for r in per_card) else 1
    (out / "run.json").write_text(json.dumps({
        "started_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "wall_seconds": round(time.time() - started, 3),
        "db": str(db), "out": str(out), "cards": cards,
        "expect_build_zip_hash": expect_zip, "evidence": evidence,
        "rows": len(rows), "atoms": len(atoms), "gaps": len(gaps),
        "exit_code": exit_code}, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8")
    return exit_code, None


def _dump(path, rows):
    with open(path, "w", encoding="utf-8", newline="\n") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
