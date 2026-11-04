# -*- coding: utf-8 -*-
"""consume.report — ④消费运行产物：76 条状态 TSV + 运行摘要 MD（契约 §6）。

- TSV 逐条一行状态（L13）：行数=输入行数，不合并不漏记；
- MD 汇总：闸门结果、状态分布、input_unchanged 校验、未支持清单明示；
  结构消费通过不宣称同版引擎行为已验证（验收三层分报）。
"""
import csv
import json
import os
from collections import Counter

from . import gate, runner

_STATUS_ORDER = ("executed_structural", "helper_pending", "handler_scope",
                 "execution_pending", "exec_error", "input_gap", "record_missing")


def write_tsv(rows, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(runner.TSV_COLS),
                           delimiter="\t", lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in runner.TSV_COLS})
    return path


def summarize(rows, gate_meta_bad, scan, unchanged_all, runs=None):
    cnt = Counter(r["status"] for r in rows)
    lines = ["# ④ 消费运行报告（helper 扩展与 C7–C8 控制流）", ""]
    lines.append("- 闸门 check_meta：" + ("通过" if not gate_meta_bad
                                         else f"不符 {gate_meta_bad}"))
    if scan is not None:
        lines.append(f"- 全池重数（R1/D1）：rt_det={scan['rt_det']}，"
                     f"unresolved_register={scan['unresolved_register']}"
                     + ("，全部相符" if not scan["bad"]
                        else f"，不符：{scan['bad']}"))
    lines.append(f"- 输入不可变：{'全部通过' if unchanged_all else '存在改动（失败）'}")
    lines.append(f"- 76 条状态分布：{dict(cnt)}")
    lines.append("- 本报告为无 live adapter 的结构模式；状态读取及副作用请求保留待执行调用")
    lines.append("- live 适配与六张样例同版引擎对照另报：[engine/engine-run.md](engine/engine-run.md)；"
                 "本结构命令不重复执行引擎场景")
    lines.append("- 完整派生轨迹：[report-traces.jsonl](report-traces.jsonl)"
                 "（实例、快照、闭包捕获、调用实参、副作用和未支持项）")
    events = [e for run in (runs or {}).values() if run.get("interp")
              for e in run["interp"].events]
    deferred = Counter(e["helper"] for e in events if e["kind"] == "side_effect_pending")
    pending = Counter(e["helper"] for e in events if e["kind"] == "helper_pending")
    runtime = Counter(e["value"]["note"] for e in events if e["kind"] == "runtime_pending")
    lines.append(f"- 引擎依赖 helper 副作用：{dict(deferred)}（AddCodeList 未执行其 IsStatus 分支）")
    lines.append(f"- 其他卡内 helper 待实现：{dict(pending)}（不属于本轮 76 个创建点；见轨迹）")
    lines.append(f"- 其他引擎待求值调用：{dict(runtime)}")
    lines.append("")
    lines.append("## 状态说明")
    lines.append("- executed_structural：结构装配已执行（绑定/快照/注册有 trace）；"
                 "不等于同版引擎行为已验证")
    lines.append("- helper_pending：helper 尚未实现装配，显式待实现")
    lines.append("- handler_scope：运行期函数未进入；L11/L12 的 helper 结构另有显式调用测试，"
                 "不将其计作载入期执行")
    lines.append("- execution_pending：函数受未知控制流或预算阻止，候选快照不冒充确定成功")
    lines.append("- input_gap / record_missing / exec_error：输入缺口或执行中止，"
                 "逐条留账不冲抵")
    lines.append("")
    lines.append("## 逐条状态")
    lines.append("| path | node_id | helper | status | detail |")
    lines.append("| --- | --- | --- | --- | --- |")
    for r in rows:
        lines.append(f"| {r['path']} | {r['node_id']} | {r['helper']} "
                     f"| {r['status']} | {r['detail']} |")
    return "\n".join(lines) + "\n"


def run_consume(conn, baseline, tsv_in, out_dir, full_scan=True):
    """闸门→逐卡消费→写出 report-76.tsv 与 report-run.md → 摘要 dict。"""
    meta_bad = gate.check_meta(conn, baseline)
    if meta_bad:
        raise GateFail(f"基线闸门不符：{meta_bad}")
    scan = gate.scan_pool(conn, baseline) if full_scan else None
    if scan and scan["bad"]:
        raise GateFail(f"全池闸门不符（R1/D1/L14）：{scan['bad']}")
    rows = runner.load_rows(tsv_in)
    if (len(rows) != baseline["lib_created_effect"]
            or len({(r["path"], r["node_id"]) for r in rows}) != len(rows)
            or Counter(r["helper"] for r in rows) != Counter(baseline["helper_counts"])):
        raise GateFail("L13 输入清单行数、唯一键或逐入口计数不符")
    registry = _registry(conn, baseline)
    # 即使跳过全池扫描，库哈希也须在求值前全部验证。
    for path in baseline.get("libs_sha256", {}):
        registry.script(path)
    runs = {}
    status_rows, unchanged = runner.consume_rows(conn, registry, rows, runs)
    tsv_path = write_tsv(status_rows,
                         os.path.join(out_dir, "report-76.tsv"))
    from .traces import write_traces
    traces_path = write_traces(runs, os.path.join(out_dir, "report-traces.jsonl"))
    md = summarize(status_rows, meta_bad, scan, unchanged, runs)
    md_path = os.path.join(out_dir, "report-run.md")
    os.makedirs(out_dir, exist_ok=True)
    with open(md_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(md)
    cnt = Counter(r["status"] for r in status_rows)
    return {"tsv": tsv_path, "md": md_path, "rows": len(status_rows),
            "counts": dict(cnt), "scan": scan, "meta_bad": meta_bad,
            "traces": traces_path, "unchanged": unchanged}


def _registry(conn, baseline):
    from .helpers import LibRegistry

    def loader(path):
        row = conn.execute("select json from v2_script where path=?",
                           (path,)).fetchone()
        return json.loads(row[0]) if row else None

    return LibRegistry(loader, baseline.get("libs_sha256") or {})


class GateFail(Exception):
    """闸门拒绝：错配停止该次验收（契约 §1）。"""
