# -*- coding: utf-8 -*-
"""cli_wire — wire 系（⑤/step-2/step-3 旁路）子命令装配集中地。

与 cli_phases.py 的分工：本模块只做 argparse 注册与默认值，cmd_* 实现
留在 cli_phases.py；cli.py 只保留对 register_wire_parsers 的一行调用。
"""
import os

_HERE = os.path.dirname(os.path.abspath(__file__))


def register_wire_parsers(sub):
    """wire 系子命令装配（cli.py 只保留一行调用）。"""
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
    p9c = sub.add_parser("wire-export-v8",
                         help="v8 全池导出：v7 五件+atoms 尾部参数两键+参数摘要")
    p9c.add_argument("--db", default=db)
    p9c.add_argument("--out", default=os.path.join(wire_dir, "export_v8"))
    p9c.add_argument("--cards", default=None,
                     help="逗号分隔卡 id 子集（缺省=全池 13,221 卡+3 库）")
    p9c.add_argument("--expect-build-zip-hash", default=None,
                     help="预期 meta.build_zip_hash（缺省=当前生产库值）")
    p9c.add_argument("--evidence-bindings", default=None,
                     help="冻结 DESTROY 账本 bindings.csv（08c），供交叉核对")
    p9c.set_defaults(fn=cli_phases.cmd_wire_export_v8)
    p9d = sub.add_parser("wire-completeness",
                         help="完整性总账：逐节点义务账+缺口清单+backlog")
    p9d.add_argument("--db", default=db)
    p9d.add_argument("--out", default=os.path.join(wire_dir,
                                                   "completeness"))
    p9d.add_argument("--expect-build-zip-hash", default=None)
    p9d.add_argument("--lua-zip", default=None,
                     help="原版 script.zip（可选；供 script_zip_sha256）")
    p9d.set_defaults(fn=cli_phases.cmd_wire_completeness)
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
    p13.set_defaults(fn=cli_phases.cmd_wire_actions)
    p14 = sub.add_parser("wire-reasons",
                         help="REASON 性质账：源码参数与完整符号树（旁路）")
    p14.add_argument("--db", default=db)
    p14.add_argument("--out", default=os.path.join(wire_dir,
                                                   "semantics-reasons"))
    p14.add_argument("--expect-build-zip-hash", default=None)
    p14.set_defaults(fn=cli_phases.cmd_wire_reasons)
    p15 = sub.add_parser("wire-closure",
                         help="closure pilot: records/cards/run (bypass)")
    p15.add_argument("--out", default=os.path.join(wire_dir,
                                                   "closure_pilot"))
    p15.add_argument("--expect-build-zip-hash", default=None)
    p15.set_defaults(fn=cli_phases.cmd_wire_closure)
    p16 = sub.add_parser("wire-pool-preview",
                         help="全池认领预览（测量，不写冻结合同产物）")
    p16.add_argument("--out", default=os.path.join(wire_dir,
                                                   "pool_preview"))
    p16.add_argument("--paths", default="",
                     help="逗号分隔的脚本路径；留空=全池")
    from . import cli_view
    p16.set_defaults(fn=cli_view.cmd_wire_pool_preview)
    p17 = sub.add_parser("wire-card-view",
                         help="逐脚本查看件（Markdown：原文/翻译/义务/缺口）")
    p17.add_argument("--out", default=os.path.join(wire_dir, "card_view"))
    p17.add_argument("--paths", default="",
                     help="逗号分隔的脚本路径；留空=全池")
    p17.add_argument("--delivery", default="",
                     help="记录交付目录（给了才写「独立核验」一节）")
    p17.add_argument("--acceptance", default="",
                     help="逐脚本验收判定目录（给了才写「验收判定」一节）")
    p17.set_defaults(fn=cli_view.cmd_wire_card_view)
