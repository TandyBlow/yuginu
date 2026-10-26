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
    if code == 2: print(f"wire-actions REFUSED: {reason}"); sys.exit(2)
    print(f"wire-actions done (exit={code}) -> {args.out}")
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


def register_wire_parsers(sub):
    """wire 系子命令装配集中地（cli.py 只保留一行调用）。"""
    import os
    from . import cli_phases
    wire_dir = os.path.join(_HERE, "docs", "wire")
    root = os.path.abspath(os.path.join(_HERE, "..", ".."))
    db = os.path.join(_HERE, "_out", "v2.sqlite3")
    p8 = sub.add_parser("wire-report",
                        help="⑤最小评分接线差异报告（三类探针）")
    p8.add_argument("--db", default=db)
    p8.add_argument("--cdb", default=os.path.join(root, "cards.cdb"))
    p8.add_argument("--strings", default=os.path.join(root, "strings.conf"))
    p8.add_argument("--cards", default="12021072,10532969,1050684")
    p8.add_argument("--out", default=wire_dir)
    p8.set_defaults(fn=cli_phases.cmd_wire_report)
    p9 = sub.add_parser("wire-export",
                        help="全池原子导出：atoms/gaps/coverage/run 四件")
    p9.add_argument("--db", default=db)
    p9.add_argument("--out", default=os.path.join(wire_dir, "export"))
    p9.add_argument("--cards", default=None,
                    help="逗号分隔卡 id 子集（缺省=全池 13,221 卡+3 库）")
    p9.add_argument("--expect-build-zip-hash", default=None,
                    help="预期 meta.build_zip_hash（缺省=当前生产库值）")
    p9.add_argument("--evidence-bindings", default=None,
                    help="冻结 DESTROY 账本 bindings.csv（08c），供交叉核对")
    p9.set_defaults(fn=cli_phases.cmd_wire_export)
    p9b = sub.add_parser("wire-export-v7",
                         help="S4 v7 全池导出：atoms+三语义键/guards/摘要")
    p9b.add_argument("--db", default=db)
    p9b.add_argument("--out", default=os.path.join(wire_dir, "export_v7"))
    p9b.add_argument("--cards", default=None,
                     help="逗号分隔卡 id 子集（缺省=全池 13,221 卡+3 库）")
    p9b.add_argument("--expect-build-zip-hash", default=None,
                     help="预期 meta.build_zip_hash（缺省=当前生产库值）")
    p9b.add_argument("--evidence-bindings", default=None,
                     help="冻结 DESTROY 账本 bindings.csv（08c），供交叉核对")
    p9b.set_defaults(fn=cli_phases.cmd_wire_export_v7)
    p10 = sub.add_parser("wire-semantics",
                         help="step-2 共享语义：归属/阶段/注册证据（旁路）")
    p10.add_argument("--db", default=db)
    p10.add_argument("--out", default=os.path.join(wire_dir, "semantics_v1"))
    p10.add_argument("--expect-build-zip-hash", default=None)
    p10.set_defaults(fn=cli_phases.cmd_wire_semantics)
    p11 = sub.add_parser("wire-targets",
                         help="step-2 S2 目标来源：origin/派生/legacy 复算")
    p11.add_argument("--db", default=db)
    p11.add_argument("--out", default=os.path.join(wire_dir,
                                                   "semantics-targets"))
    p11.add_argument("--expect-build-zip-hash", default=None)
    p11.set_defaults(fn=cli_phases.cmd_wire_targets)
    p12 = sub.add_parser("wire-guards",
                         help="step-2 S3 分支守卫：条件指针/极性/外罩（旁路）")
    p12.add_argument("--db", default=db)
    p12.add_argument("--out", default=os.path.join(wire_dir,
                                                   "semantics-guards"))
    p12.add_argument("--targets", default=None,
                     help="冻结 semantics-targets.jsonl（缺省=仓库冻结件）")
    p12.add_argument("--v6", default=None,
                     help="冻结 export_v6/coverage.json（缺省=仓库冻结件）")
    p12.add_argument("--expect-build-zip-hash", default=None)
    p12.set_defaults(fn=cli_phases.cmd_wire_guards)
    p13 = sub.add_parser("wire-actions",
                         help="step-3 动作族细分：调用点参数事实（旁路）")
    p13.add_argument("--db", default=db)
    p13.add_argument("--out", default=os.path.join(wire_dir,
                                                   "semantics-actions"))
    p13.add_argument("--expect-build-zip-hash", default=None)
    p13.set_defaults(fn=cli_phases.cmd_wire_actions)def cmd_consume(args):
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
