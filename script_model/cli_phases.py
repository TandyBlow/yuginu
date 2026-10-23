# -*- coding: utf-8 -*-
"""cli_phases — 下游阶段子命令实现：④消费、⑤接线报告与全池原子导出。

与 cli.py 的分工：本模块只放④/⑤阶段的 cmd_* 实现，解析器装配仍在 cli.py；
产物路径默认 script_model/docs/{consume,wire}/。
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
