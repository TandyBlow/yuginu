# -*- coding: utf-8 -*-
"""wire.export_v8 — v8 全池导出：v7 语义装配 + 双参数层整卡原子提交。

每脚本先经 export._export_row(sem=True) 在独立 invoke 临时桶内完成 v7 装配
（语义/基础失败卡沿用 semantic_error_cards 整卡清空）；健康卡再跑参数适配器
（export_params.attach）：失败按首个失败阶段记 parameter_error_cards 与
error_stages，清洗后的 stage 消息在 finalize_card 之前追加进 card errors
——status=error 由既有优先级产生，ledger 不改；该卡丢弃本次全部成功贡献
（atoms/gaps/guards/协议组/站点统计/Invoke/S1–S3 与参数摘要增量），仅留
status=error 与带 stage 的已清洗 error gap，健康脚本继续。全部卡包处理完、
版本策略通过后才创建输出并写五件：atoms（v7 行字节尾部追加 actions/
reasons 两键）/gaps/guards 与 v7 同参数字节，coverage=v7 全键+
parameters_summary，run（schema=v8、parameters=true）。退出码 0/1/2 沿用
既有契约：零错误／交付健康部分且有脚本错误／闸门或版本拒绝零新产物。
"""
import json
import pathlib
import time

from . import export_sem
from .export import _dump, _export_row, _gap, _INVOKE_KEYS
from .export_params import ParamError, attach
from .export_params_summary import (accumulate, count_error, finalize,
                                    fold, new_pool)
from .gate import DEFAULT_BUILD_ZIP_HASH, load_rows, sanitize
from .ledger import build_coverage, finalize_card


def _flush(out, atoms, gaps, guards, coverage, run_row):
    out.mkdir(parents=True, exist_ok=True)
    _dump(out / "atoms.jsonl", atoms)
    _dump(out / "gaps.jsonl", gaps)
    _dump(out / "guards.jsonl", guards)
    (out / "coverage.json").write_text(
        json.dumps(coverage, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8")
    (out / "run.json").write_text(
        json.dumps(run_row, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8")


def _commit(pool_stats, row_stats, invoke_pool, bucket):
    for key, n in bucket.items():
        invoke_pool[key] += n  # 逐键相加（dict.update 会用 0 覆盖池值）
    for family, counts in row_stats.items():
        slot = pool_stats.setdefault(family, {})
        for key, n in counts.items():
            slot[key] = slot.get(key, 0) + n


def run_export_v8(db, out, cards=None,
                  expect_zip=DEFAULT_BUILD_ZIP_HASH, evidence=None):
    """返回 (退出码, 拒绝原因)；五件产物确定性写入 out。"""
    started = time.time()
    out = pathlib.Path(out)
    secrets = [(str(db), "<db>"), (str(out), "<out>")]
    if cards is not None and len(cards) == 0:
        return 2, "empty_selection"
    rows, meta, gate = load_rows(db, cards, expect_zip)
    if gate:
        return 2, gate if isinstance(gate, str) else gate[0]
    sem_summary = export_sem.new_summary()
    param_pool = new_pool()
    invoke_stats = dict.fromkeys(_INVOKE_KEYS, 0)
    per_card, atoms, gaps, guards, groups = [], [], [], [], []
    stats, version_ok = {}, True
    for path, kind, v2_status, sha, blob in rows:
        bucket = dict.fromkeys(_INVOKE_KEYS, 0)
        card, row_atoms, row_gaps, vok, row_stats, row_groups, sem_out = \
            _export_row((path, kind, v2_status, sha, blob), secrets, bucket,
                        sem=True)
        version_ok = version_ok and vok
        inc = None
        if card["errors"]:
            row_gaps = [g for g in row_gaps if g["gap_kind"] == "error"]
            row_atoms, row_groups, row_stats = [], [], {}
            sem_summary["semantic_error_cards"] += sem_out == "failed"
            sem_out = None
        else:
            try:
                kinds = attach(json.loads(blob), path, row_atoms)
                inc = fold(row_atoms, kinds)
            except ParamError as exc:
                message = sanitize(f"parameter_{exc.stage}: {exc}", secrets)
                card["errors"].append(message)
                row_gaps = [_gap(card.get("card_id"), kind, path, "error",
                                 exception=message)]
                row_atoms, row_groups, row_stats = [], [], {}
                bucket = dict.fromkeys(_INVOKE_KEYS, 0)
                sem_out, inc = None, None
                count_error(param_pool, exc.stage)
        per_card.append(finalize_card(card, len(row_atoms), len(row_gaps)))
        atoms.extend(row_atoms)
        gaps.extend(row_gaps)
        groups.extend(row_groups)
        _commit(stats, row_stats, invoke_stats, bucket)
        if sem_out and sem_out != "failed":
            guards.extend(sem_out[0])
            export_sem.add_summary(sem_summary, sem_out[1])
        if inc is not None:
            accumulate(param_pool, inc)
    if not version_ok:
        return 2, "format_version_policy"
    selected = None if cards is None else {int(c) for c in cards}
    coverage = build_coverage(meta, per_card, atoms, gaps, evidence=evidence,
                              selected_cards=selected, site_stats=stats,
                              protocol_groups=groups,
                              invoke_stats=invoke_stats)
    coverage["semantics_summary"] = export_sem.finalize_summary(sem_summary)
    coverage["parameters_summary"] = finalize(param_pool)
    exit_code = 0 if all(r["status"] != "error" for r in per_card) else 1
    run_row = {"started_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
               "wall_seconds": round(time.time() - started, 3),
               "db": str(db), "out": str(out), "cards": cards,
               "expect_build_zip_hash": expect_zip, "evidence": evidence,
               "rows": len(rows), "atoms": len(atoms), "gaps": len(gaps),
               "exit_code": exit_code, "schema": "v8", "sem": True,
               "guards": len(guards), "parameters": True}
    _flush(out, atoms, gaps, guards, coverage, run_row)
    return exit_code, None
