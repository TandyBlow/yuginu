# -*- coding: utf-8 -*-
"""wire.guards_run — S3 驱动：semantics-guards.jsonl + coverage（旁路）。

输入三件全只读：script DB（gate.load_rows 同链）、冻结 semantics-targets
.jsonl（witness/derivation 证据指针）、冻结 export_v6/coverage.json
（protocol_region 集，与待核对 flags 同源）。行=(path,ptr) 去重四族指针
×守卫链；R4 原子化：单卡先完整构建，成功才入总表，失败卡零行结尾
exit 1。coverage 记录 build zip hash、两冻结输入 sha256 与来源集计数；
行按 (path,ptr) 字典序，摘要无时间字段，重跑逐字节一致。
"""
import collections
import hashlib
import json
import pathlib

from .gate import DEFAULT_BUILD_ZIP_HASH, load_rows, sanitize
from .guards import chain, collect
from .semantics import _records

_WIRE_DIR = pathlib.Path(__file__).resolve().parent.parent / "docs" / "wire"
DEFAULT_TARGETS = str(_WIRE_DIR / "semantics-targets"
                      / "semantics-targets.jsonl")
DEFAULT_V6 = str(_WIRE_DIR / "export_v6" / "coverage.json")


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _load_frozen(targets_path, v6_path):
    """冻结输入接线：按 path 分组证据行与 region 站点（缺件由调用方拒）。"""
    evidence = collections.defaultdict(list)
    targets_rows = 0
    with open(targets_path, encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            evidence[row["path"]].append(row)
            targets_rows += 1
    coverage = json.loads(pathlib.Path(v6_path).read_text(encoding="utf-8"))
    regions = collections.defaultdict(set)
    for group in coverage["special_summon_protocol"]["groups"]:
        for r in group["regions"]:
            regions[group["path"]].add(r["site"])
    region_n = sum(len(v) for v in regions.values())
    return evidence, regions, targets_rows, region_n


def _guard_stats(out_rows):
    kinds = collections.Counter()
    lit = {"taken_lit_false": 0, "negated_lit_true": 0}
    for r in out_rows:
        for el in r["guards"]:
            kinds[el["kind"]] += 1
            if el["kind"] != "if":
                continue
            for e in el.get("taken") or ():
                lit["taken_lit_false"] += e["lit"] == "false"
            for e in el.get("negated") or ():
                lit["negated_lit_true"] += e["lit"] == "true"
    return kinds, lit


def _summary(out_rows, errors, total, meta, targets_rows, region_n,
             sha_targets, sha_v6):
    fam_counts = collections.Counter(f for r in out_rows
                                     for f in r["families"])
    kinds, lit = _guard_stats(out_rows)
    return {
        "schema_version": 1,
        "rows": len(out_rows), "input_rows": total,
        "key_check": {"records": targets_rows,
                      "distinct_site_family_rows":
                          fam_counts.get("site", 0),
                      "unique_path_ptr": len(out_rows)},
        "families": dict(sorted(fam_counts.items())),
        "sources": {"targets_rows": targets_rows,
                    "region_sites": region_n,
                    "build_zip_hash": meta.get("build_zip_hash"),
                    "sha256_targets": sha_targets,
                    "sha256_v6": sha_v6},
        "guard_kinds": dict(sorted(kinds.items())),
        "closure_crossings": kinds.get("closure", 0),
        "lit_observation": lit,
        "errors": errors}


def run_guards(db, out, targets_path=None, v6_path=None,
               expect_zip=DEFAULT_BUILD_ZIP_HASH):
    """返回退出码；产物=semantics-guards.jsonl + coverage 摘要。"""
    targets_path = targets_path or DEFAULT_TARGETS
    v6_path = v6_path or DEFAULT_V6
    for p in (targets_path, v6_path):
        if not pathlib.Path(p).is_file():
            return 2, "frozen_input_missing"
    rows, meta, failed = load_rows(db, None, expect_zip)
    if failed:
        return 2, failed if isinstance(failed, str) else failed[0]
    try:
        evidence, regions, targets_rows, region_n = \
            _load_frozen(targets_path, v6_path)
    except (json.JSONDecodeError, KeyError, TypeError, OSError) as exc:
        return 2, f"frozen_input_invalid: {type(exc).__name__}: {exc}"
    secrets = [(str(db), "<db>")]
    out_rows, errors = [], []
    db_paths = {r[0] for r in rows}
    absent = sorted({p for p in list(evidence) + list(regions)
                     if p not in db_paths})
    if absent:  # 冻结请求 path 必须全部可消费，缺卡拒绝（不得静默成功）
        return 2, f"request_paths_missing_from_db: {absent[:5]}"
    for path, kind, status, sha, blob in rows:
        try:
            script = json.loads(blob)
            if not isinstance(script, dict):
                raise ValueError("script_not_object")
            records = _records(script)
            ptr_fams = collect(records, evidence.get(path, ()),
                               regions.get(path, ()))
            card_rows = [{"path": path, "ptr": ptr, "families": fams,
                          "guards": chain(script, ptr)}
                         for ptr, fams in sorted(ptr_fams.items())]
            out_rows.extend(card_rows)  # R4：整卡构建成功后才入总表
        except Exception as exc:  # 逐卡隔离：失败卡零行继续，结尾 exit 1
            errors.append({"path": path,
                           "error": sanitize(f"{type(exc).__name__}: {exc}",
                                             secrets)})
    out_rows.sort(key=lambda r: (r["path"], r["ptr"]))
    keys = [(r["path"], r["ptr"]) for r in out_rows]
    assert len(set(keys)) == len(keys), "主键 (path,ptr) 不唯一"
    out = pathlib.Path(out)
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "semantics-guards.jsonl", "w", encoding="utf-8",
              newline="\n") as stream:
        for row in out_rows:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    coverage = _summary(out_rows, errors, len(rows), meta, targets_rows,
                        region_n, _sha256(targets_path), _sha256(v6_path))
    (out / "semantics-guards-coverage.json").write_text(
        json.dumps(coverage, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8")
    print(f"guards rows={len(out_rows)} errors={len(errors)}")
    return (1 if errors else 0), None
