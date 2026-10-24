# -*- coding: utf-8 -*-
"""wire.semantics — wire-semantics 驱动：semantics.jsonl + 摘要（旁路产物）。

不动 wire-export：行=v6 全部原子记录的 (path, site, atom_type) 身份
（23,162；site 分配与 export 同一 map/classify 管线）；语义结论按
attribution 契约 v2。确定性：行按主键稳定排序、摘要无时间字段，
重跑逐字节一致；逐卡隔离，失败卡入 errors 结尾 exit 1。
"""
import collections
import json
import pathlib
import time

from .attribution import build_context, conclude
from .gate import DEFAULT_BUILD_ZIP_HASH, load_rows, sanitize
from .map import map_script
from .sites import classify, scan_sources


def _records(script):
    """与 export._export_row 同管线的记录+site 分配（逐字节同键）。"""
    records = map_script(script)
    sites = scan_sources(script)
    _cls, uncovered, record_sites = classify(script, sites)
    for record in records:
        record.setdefault("sub_type", "")
        key = (record.get("function"), record.get("span"), record["atom_type"])
        paths = record_sites.get(key, [])
        record["site"] = paths.pop(0) if paths else None
    return records


def run_semantics(db, out, expect_zip=DEFAULT_BUILD_ZIP_HASH):
    """返回退出码；产物=semantics.jsonl + semantics-coverage.json。"""
    started = time.time()
    rows, meta, failed = load_rows(db, None, expect_zip)
    if failed:
        return 2, failed if isinstance(failed, str) else failed[0]
    secrets = [(str(db), "<db>")]
    sem_rows, errors = [], []
    for path, kind, status, sha, blob in rows:
        try:
            script = json.loads(blob)
            if not isinstance(script, dict):
                raise ValueError("script_not_object")
            ctx = build_context(script)
            sem_rows.extend(conclude(ctx, r) for r in _records(script))
        except Exception as exc:  # 逐卡隔离：失败卡零行继续，结尾 exit 1
            errors.append({"path": path,
                           "error": sanitize(f"{type(exc).__name__}: {exc}",
                                             secrets)})
    sem_rows.sort(key=lambda r: (r["path"], r["site"] or "", r["atom_type"]))
    keys = [(r["path"], r["site"], r["atom_type"]) for r in sem_rows]
    assert len(set(keys)) == len(keys), "主键 (path,site,atom_type) 不唯一"
    out = pathlib.Path(out)
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "semantics.jsonl", "w", encoding="utf-8",
              newline="\n") as stream:
        for row in sem_rows:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    coverage = _summary(sem_rows, errors, len(rows))
    (out / "semantics-coverage.json").write_text(
        json.dumps(coverage, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8")
    print(f"semantics rows={len(sem_rows)} errors={len(errors)} "
          f"wall={round(time.time() - started, 3)}s")
    return (1 if errors else 0), None


def _summary(rows, errors, total_rows):
    by_status = collections.Counter(r["effect_attribution"]["status"]
                                    for r in rows)
    attribution_open = collections.Counter(
        r["unknown_reasons"][0] if r["unknown_reasons"] else "none"
        for r in rows if r["effect_attribution"]["status"] == "unattributed")
    phase_open = collections.Counter(
        r["phase"]["reason"] for r in rows if r["phase"]["value"] is None)
    phase_known = collections.Counter(
        r["phase"]["value"] for r in rows if r["phase"]["value"])
    destroy20 = [
        {"path": r["path"], "function": r["function"],
         "status": r["effect_attribution"]["status"],
         "entries": r["effect_attribution"]["entries"],
         "phase": r["phase"], "unknown_reasons": r["unknown_reasons"]}
        for r in rows if r["atom_type"] == "DESTROY"
        and "direct" not in {m for e in r["effect_attribution"]["entries"]
                             for m in e["mechanisms"]}]
    return {
        "schema_version": 1,
        "rows": len(rows), "input_rows": total_rows,
        "key_check": {"records": len(rows),
                      "unique_path_site_atom": len({(r["path"], r["site"],
                                                     r["atom_type"])
                                                    for r in rows}),
                      "distinct_path_site": len({(r["path"], r["site"])
                                                 for r in rows})},
        "by_status": dict(sorted(by_status.items())),
        "resolution_complete": sum(1 for r in rows
                                   if r["effect_attribution"]
                                   ["resolution_complete"]),
        "phase_known_by_role": dict(sorted(phase_known.items())),
        "attribution_open_by_reason": dict(sorted(attribution_open.items())),
        "phase_open_by_reason": dict(sorted(phase_open.items())),
        "destroy_no_direct_reference": destroy20,
        "lib_rows": sum(1 for r in rows if r["lib"]),
        "errors": errors}
