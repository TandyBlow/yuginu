# -*- coding: utf-8 -*-
"""cli_phases — 下游阶段子命令实现：④消费、⑤接线报告与各阶段旁路导出。

与 cli.py/cli_wire.py 的分工：本模块只放 cmd_* 实现，解析器装配在
cli.py（④ consume）与 cli_wire.py（wire 系子命令）；产物路径默认
script_model/docs/{consume,wire}/。
"""
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))


def cmd_wire_report(args):
    """⑤最小评分接线报告：V2 三类动作原子 → 评分输入映射差异。"""
    import sqlite3
    from .wire import build_report, write_report
    conn = sqlite3.connect(args.db)
    cards = [int(x) for x in args.cards.split(",")]
    report = build_report(conn, args.cdb, args.strings, cards)
    mp, jp = write_report(report, args.out)
    n = sum(len(c.get("v2_records", [])) for c in report["cards"])
    print(f"wire-report done: {n} 条接线记录 {len(report['cards'])} 卡 -> {mp}")


def cmd_wire_export(args):
    """全池原子导出：atoms/gaps/coverage 三件确定性产物 + run.json。

    退出码：0=闸门全过且零 error 行；1=已交付但存在 error 行；
    2=闸门/版本失败策略（非零、零产物）。"""
    from .wire.export import DEFAULT_BUILD_ZIP_HASH, run_export
    cards = None if args.cards is None else [int(x) for x in
                                             args.cards.split(",") if x]
    expect_zip = args.expect_build_zip_hash or DEFAULT_BUILD_ZIP_HASH
    code, reason = run_export(args.db, args.out, cards=cards,
                              expect_zip=expect_zip,
                              evidence=args.evidence_bindings)
    if code == 2:
        print(f"wire-export REFUSED: {reason}")
        sys.exit(2)
    print(f"wire-export done (exit={code}) -> {args.out}")
    sys.exit(code)


def cmd_wire_export_v7(args):
    """S4 v7 全池导出：v6 四件（atoms 旧字段字节前缀不变+三语义键、gaps、
    coverage+semantics_summary、run）+ guards.jsonl 档案。

    退出码同 wire-export：0/1/2 策略一致；语义装配失败卡只留 error 账。"""
    from .wire.export import DEFAULT_BUILD_ZIP_HASH, run_export
    cards = None if args.cards is None else [int(x) for x in
                                             args.cards.split(",") if x]
    expect_zip = args.expect_build_zip_hash or DEFAULT_BUILD_ZIP_HASH
    code, reason = run_export(args.db, args.out, cards=cards,
                              expect_zip=expect_zip,
                              evidence=args.evidence_bindings,
                              sem=True)
    if code == 2:
        print(f"wire-export-v7 REFUSED: {reason}")
        sys.exit(2)
    print(f"wire-export-v7 done (exit={code}) -> {args.out}")
    sys.exit(code)


def cmd_wire_export_v8(args):
    """v8 全池导出：v7 五件字节契约 + atoms 尾部 actions/reasons 两键、
    coverage 增 parameters_summary、run(schema=v8, parameters=true)。

    退出码同 wire-export：0/1/2 策略一致；语义失败沿用 semantic_error_cards，
    参数阶段失败只记 parameter_error_cards/error_stages。"""
    from .wire.export import DEFAULT_BUILD_ZIP_HASH
    from .wire.export_v8 import run_export_v8
    cards = None if args.cards is None else [int(x) for x in
                                             args.cards.split(",") if x]
    expect_zip = args.expect_build_zip_hash or DEFAULT_BUILD_ZIP_HASH
    code, reason = run_export_v8(args.db, args.out, cards=cards,
                                 expect_zip=expect_zip,
                                 evidence=args.evidence_bindings)
    if code == 2:
        print(f"wire-export-v8 REFUSED: {reason}")
        sys.exit(2)
    print(f"wire-export-v8 done (exit={code}) -> {args.out}")
    sys.exit(code)


def cmd_wire_completeness(args):
    """完整性总账（§五.2）：node_ledger/coverage_matrix/per_card/backlog/run。

    退出码：0=审计执行且总账交付（gap_listed 正常）；1=存在 audit_failed；
    2=闸门/版本策略拒绝零产物。"""
    from .wire.gate import DEFAULT_BUILD_ZIP_HASH
    from .wire.completeness_run import run_completeness
    code, reason = run_completeness(
        args.db, args.out,
        expect_zip=args.expect_build_zip_hash or DEFAULT_BUILD_ZIP_HASH,
        lua_zip=args.lua_zip)
    if code == 2:
        print(f"wire-completeness REFUSED: {reason}")
        sys.exit(2)
    print(f"wire-completeness done (exit={code}) -> {args.out}")
    sys.exit(code)


def cmd_wire_semantics(args):
    """step-2 共享语义层（旁路产物）：semantics.jsonl + coverage 摘要。

    退出码：0=全卡成功；1=存在逐卡 error（产物照交）；2=闸门失败零产物。"""
    from .wire.semantics import run_semantics
    code, reason = run_semantics(args.db, args.out)
    if code == 2:
        print(f"wire-semantics REFUSED: {reason}")
        sys.exit(2)
    print(f"wire-semantics done (exit={code}) -> {args.out}")
    sys.exit(code)


def cmd_wire_targets(args):
    """S2 目标来源（旁路产物）：semantics-targets.jsonl + coverage 摘要。

    退出码：0=全卡成功；1=存在逐卡 error（产物照交）；2=闸门失败零产物。"""
    from .wire.targets_run import run_targets
    code, reason = run_targets(args.db, args.out)
    if code == 2:
        print(f"wire-targets REFUSED: {reason}")
        sys.exit(2)
    print(f"wire-targets done (exit={code}) -> {args.out}")
    sys.exit(code)


def cmd_wire_actions(args):
    """step-3 动作族细分（旁路）：semantics-actions.jsonl + coverage。

    退出码：0=全脚本成功；1=有逐脚本 error（产物照交）；2=闸门失败。"""
    from .wire.gate import DEFAULT_BUILD_ZIP_HASH
    from .wire.actions_run import run_actions
    code, reason = run_actions(args.db, args.out,
                               expect_zip=args.expect_build_zip_hash
                               or DEFAULT_BUILD_ZIP_HASH)
    if code == 2:
        print(f"wire-actions REFUSED: {reason}")
        sys.exit(2)
    print(f"wire-actions done (exit={code}) -> {args.out}")
    sys.exit(code)


def cmd_wire_closure(args):
    """wire-closure pilot: records/cards/run；exit 0=all closed, 1=open,
    2=gate/version refused with zero artifacts."""
    from .wire.closure_run import run
    code = run(args.out, args.expect_build_zip_hash)
    print(f"wire-closure done (exit={code}) -> {args.out}")
    sys.exit(code)


def cmd_wire_reasons(args):
    """REASON source evidence; exit 0/1/2 follows the existing wire contract."""
    from .wire.gate import DEFAULT_BUILD_ZIP_HASH
    from .wire.reasons_run import run_reasons
    code, reason = run_reasons(args.db, args.out,
                               expect_zip=args.expect_build_zip_hash
                               or DEFAULT_BUILD_ZIP_HASH)
    if code == 2:
        print(f"wire-reasons REFUSED: {reason}")
        sys.exit(2)
    print(f"wire-reasons done (exit={code}) -> {args.out}")
    sys.exit(code)


def cmd_wire_guards(args):
    """S3 分支守卫（旁路产物）：semantics-guards.jsonl + coverage 摘要。

    退出码：0=全卡成功；1=存在逐卡 error（产物照交）；2=闸门失败零产物。"""
    from .wire.gate import DEFAULT_BUILD_ZIP_HASH
    from .wire.guards_run import run_guards
    code, reason = run_guards(args.db, args.out, args.targets, args.v6,
                              expect_zip=args.expect_build_zip_hash
                              or DEFAULT_BUILD_ZIP_HASH)
    if code == 2:
        print(f"wire-guards REFUSED: {reason}")
        sys.exit(2)
    print(f"wire-guards done (exit={code}) -> {args.out}")
    sys.exit(code)


def cmd_consume(args):
    """④消费：闸门→76 条逐卡执行→report-76.tsv + report-run.md。
    只读库，不经过③构建连接（避免载入 Lua 解析依赖）。"""
    import json
    import sqlite3
    from .consume import run_consume
    conn = sqlite3.connect(args.db)
    with open(args.baseline, encoding="utf-8") as f:
        baseline = json.load(f)
    out = run_consume(conn, baseline, args.tsv, args.out,
                      full_scan=not args.skip_scan)
    print(f"consume done: {out['rows']} 行 {out['counts']} -> {out['tsv']}")
    if out.get("scan"):
        print(f"  全池重数 rt_det={out['scan']['rt_det']} "
              f"unresolved_register={out['scan']['unresolved_register']}")
