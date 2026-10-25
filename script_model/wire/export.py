# -*- coding: utf-8 -*-
"""wire.export — 全池原子导出：一条命令产出 atoms/gaps/coverage/run 四件。

- 库级闸门（gate.py）：只读、存在性、meta.build_complete、表结构、预期
  build_zip_hash、选集非空且全部存在——任一失败 exit 2、零产物；版本失败
  策略同拒绝交付；
- 逐行校验（JSON 对象/format_version/行哈希）与映射扫描全程逐卡隔离，
  error 卡零 atoms 后继续，结尾有 error 即 exit 1（产物照交）；
- 状态优先级 error > v2_partial > gaps_detected > ok_records > ok_empty；
- 确定性：三件语义产物无时间/耗时/路径（只入 run.json）；错误摘要清洗路径；
  全池 13,224 = 13,221 卡 + 3 库，子集模式 = 精确选中卡（不含库）。
"""
import json
import pathlib, time
from .context import annotate, effect_refs
from .gate import DEFAULT_BUILD_ZIP_HASH, EXPECTED_FORMAT_VERSION, load_rows, sanitize
from .ledger import build_coverage, finalize_card
from .map import map_script
from .receiver_provenance import build_env as receiver_env
from .sites import WIRED_METHODS, classify, scan_sources

_INVOKE_KEYS = ("passed_native", "blocked_unprovable", "blocked_user_value", "invoke_barriers_released")
from .summon_groups import annotate_protocol

def _gap(card_id, source_kind, path, gap_kind, site=None, function=None,
         **detail):
    row = {"card_id": card_id, "source_kind": source_kind, "path": path,
           "gap_kind": gap_kind, "detail": detail}
    if site is not None:
        row["site"] = site
    if function is not None:
        row["function"] = function
    return row


def _export_row(row, secrets, invoke_stats=None, sem=False):
    """一行 → per_card/atoms/gaps/version_ok/sites 统计/特召结构组。
    解析/校验/映射/扫描/语义装配全程逐卡隔离：异常记 error、零 atoms，
    其余卡继续（结尾 exit 1）；sem=True 时 invoke 用卡级桶成功才并入。"""
    path, kind, v2_status, sha, blob = row
    errors, gaps, atoms, sites, groups = [], [], [], [], []
    sem_out, version_ok = None, True
    card_invoke = dict.fromkeys(_INVOKE_KEYS, 0) if sem else invoke_stats
    script, cid = None, None
    try:
        script = json.loads(blob)
        if not isinstance(script, dict):
            errors.append(f"script_not_object:{type(script).__name__}")
    except (TypeError, ValueError) as exc:  # TypeError：SQL NULL 的 json 列
        errors.append(sanitize(str(exc), secrets))
    if not errors:
        cid = script.get("card_id")
        try:
            fmt = script.get("format_version")
            version_ok = fmt == EXPECTED_FORMAT_VERSION
            if not version_ok:
                errors.append(f"format_version:{fmt!r}")
            elif (script.get("source") or {}).get("sha256") != sha:
                errors.append("source_sha_mismatch")
            if not errors:
                refs = effect_refs(script)
                for record in map_script(script):
                    record.setdefault("sub_type", "")
                    record["source_kind"] = kind
                    record["script_sha256"] = sha
                    annotate(record, refs)
                    atoms.append(record)
                sites = scan_sources(script)
                _cls, uncovered, record_sites = classify(script, sites)
                for record in atoms:
                    key = (record.get("function"), record.get("span"),
                           record["atom_type"])
                    paths = record_sites.get(key, [])
                    record["site"] = site = paths.pop(0) if paths else None
                    expr_args = record.pop("expr_args", None) or {}
                    for field, idx in expr_args.items():
                        record[field] = (f"{site}/args/{idx}"
                                         if site and idx is not None else None)
                missing = sum(1 for r in atoms if r["site"] is None)
                if missing:
                    # 身份对齐失败（map/scan 间深拷贝或 json 往返）＝全部退化
                    # 为 unsupported 的前兆：按卡级 error 交付，不静默
                    errors.append(f"records_without_site:{missing}")
                snapshots = receiver_env(script, refs) \
                    if any(a.get("summon_phase") for a in atoms) else None
                groups = annotate_protocol(script, atoms, sites, snapshots,
                                           card_invoke)
                if sem:
                    from .export_sem import enrich
                    try: sem_out = enrich(script, atoms, groups, path)
                    except Exception:
                        sem_out = "failed"; raise  # 窄边界：仅语义失败记 failed
                for site in uncovered:
                    gaps.append(_gap(cid, kind, path, "uncovered_wired_site",
                                     site=site["path"], function=site["fname"],
                                     method=site["method"], form=site["form"]))
                for site in sites:
                    if site["method"] not in WIRED_METHODS:
                        gaps.append(_gap(cid, kind, path, "unsupported_call",
                                         site=site["path"],
                                         function=site["fname"],
                                         method=site["method"],
                                         form=site["form"]))
                for uid in script.get("unexplained_ids") or []:
                    gaps.append(_gap(cid, kind, path, "unexplained_construct",
                                     unexplained_id=uid))
        except Exception as exc:  # 逐卡隔离：映射/扫描/语义崩溃不中止全池
            errors.append(sanitize(f"{type(exc).__name__}: {exc}", secrets))
            atoms.clear()
            sites, groups = [], []
            if sem_out != "failed": sem_out = None  # 非语义阶段失败不计账
    if sem and not errors:  # 逐键相加（dict.update 会用本卡 0 覆盖池值）
        for k, v in card_invoke.items(): invoke_stats[k] += v
    stats = {}
    for site in sites:
        for family, outcome in site.get("family_classifications", {}).items():
            slot = stats.setdefault(family, {})
            slot[outcome] = slot.get(outcome, 0) + 1
    for message in errors:
        gaps.append(_gap(cid, kind, path, "error", exception=message))
    card = {"card_id": cid, "source_kind": kind, "path": path,
            "v2_status": v2_status, "errors": errors}
    return card, atoms, gaps, version_ok, stats, groups, \
        sem_out if sem else None


def run_export(db, out, cards=None, expect_zip=DEFAULT_BUILD_ZIP_HASH,
               evidence=None, sem=False):
    """返回退出码；三件语义产物确定性地写入 out，run.json 单独。
    退出码：0=闸门全过且零 per-card error；1=已交付但有 error 行；
    2=闸门/版本失败策略——非零、零产物。sem=True（v7）：语义装配失败卡
    只提交 error 账（普通产物与池级计数不入池），另写 guards 与摘要。"""
    started = time.time()
    out = pathlib.Path(out)
    secrets = [(str(db), "<db>"), (str(out), "<out>")]
    if cards is not None and len(cards) == 0:
        return 2, "empty_selection"
    rows, meta, gate = load_rows(db, cards, expect_zip)
    if gate:
        return 2, gate if isinstance(gate, str) else gate[0]
    sem_mod, guard_rows, summary = None, [], None
    if sem:
        from . import export_sem as sem_mod
        summary = sem_mod.new_summary()
    per_card, atoms, gaps, stats, groups = [], [], [], {}, []
    invoke_stats = dict.fromkeys(_INVOKE_KEYS, 0)
    version_ok = True
    for row in rows:
        card, row_atoms, row_gaps, vok, row_stats, row_groups, sem_out = \
            _export_row(row, secrets, invoke_stats, sem=sem)
        version_ok = version_ok and vok
        if sem and card["errors"]:
            row_gaps = [g for g in row_gaps if g["gap_kind"] == "error"]
            row_atoms, row_groups, row_stats = [], [], {}
            summary["semantic_error_cards"] += sem_out == "failed"
            sem_out = None
        per_card.append(finalize_card(card, len(row_atoms), len(row_gaps)))
        atoms.extend(row_atoms)
        gaps.extend(row_gaps)
        groups.extend(row_groups)
        if sem_out and sem_out != "failed":
            guard_rows.extend(sem_out[0])
            sem_mod.add_summary(summary, sem_out[1])
        for family, counts in row_stats.items():
            slot = stats.setdefault(family, {})
            for key, n in counts.items():
                slot[key] = slot.get(key, 0) + n
    if not version_ok:
        return 2, "format_version_policy"
    selected = None if cards is None else {int(c) for c in cards}
    coverage = build_coverage(meta, per_card, atoms, gaps, evidence=evidence,
                              selected_cards=selected, site_stats=stats,
                              protocol_groups=groups, invoke_stats=invoke_stats)
    if sem: coverage["semantics_summary"] = sem_mod.finalize_summary(summary)
    out.mkdir(parents=True, exist_ok=True)
    _dump(out / "atoms.jsonl", atoms)
    _dump(out / "gaps.jsonl", gaps)
    if sem: _dump(out / "guards.jsonl", guard_rows)
    (out / "coverage.json").write_text(
        json.dumps(coverage, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8")
    exit_code = 0 if all(r["status"] != "error" for r in per_card) else 1
    run_row = {"started_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
               "wall_seconds": round(time.time() - started, 3),
               "db": str(db), "out": str(out), "cards": cards,
               "expect_build_zip_hash": expect_zip, "evidence": evidence,
               "rows": len(rows), "atoms": len(atoms), "gaps": len(gaps),
               "exit_code": exit_code}
    if sem: run_row.update({"schema": "v7", "sem": True,
                            "guards": len(guard_rows)})
    (out / "run.json").write_text(json.dumps(run_row, ensure_ascii=False,
                                             indent=1) + "\n",
                                  encoding="utf-8")
    return exit_code, None


def _dump(path, rows):
    with open(path, "w", encoding="utf-8", newline="\n") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
