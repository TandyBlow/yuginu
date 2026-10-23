# -*- coding: utf-8 -*-
"""cli — script_model 命令行入口。

用法（.venv-scriptmodel 环境，仓库根执行）：
  python -m script_model.cli inventory [--zip <script.zip>] [--db <sqlite>] [--workers 8]
  python -m script_model.cli manifest  --zip <zip> --cdb cards.cdb --strings strings.conf
  python -m script_model.cli report    --zip <zip> [--db <sqlite>]

产物写 script_model/docs/inventory/：1-versions.md / 2-structures.md / 3-failures.md /
4-gaps.md / 5-detail.tsv.gz（可追溯明细）。
manifest/report 前核对数据库 build_zip_hash 与 --zip 一致，不一致拒绝执行（评审要求）。

③ 转换子命令：
  python -m script_model.cli convert        [--zip <script.zip>] [--db v2.sqlite3] [--workers 8]
  python -m script_model.cli convert-report [--zip <script.zip>] [--db v2.sqlite3]
  python -m script_model.cli convert-ledger [--zip <script.zip>] [--db v2.sqlite3]
产物：_out/v2.sqlite3（逐脚本 V2 JSON）+ docs/convert/build.md（card/lib 分列+
汇总+失败明细，failures.tsv.gz 备查）+ docs/convert/ledger.{md,tsv.gz}
（完成率台账，④消费层直接输入）。convert-report/convert-ledger 前核对
build_complete 与 build_zip_hash（中断即拒绝）。
"""
import argparse
import io
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.environ.get("YUGINU_ROOT") or os.path.abspath(os.path.join(_HERE, ".."))
_DEFAULT_DB = os.path.join(_HERE, "_out", "inventory.sqlite3")
_OUT_DIR = os.path.join(_HERE, "docs", "inventory")
_CONVERT_OUT = os.path.join(_HERE, "docs", "convert")
_DEFAULT_ZIP = "D:/software/MDPro3/Data/script.zip"
_ENGINE_DIR_DEFAULT = "D:/software/MDPro3"

if sys.stdout.encoding != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")


def _out(name):
    os.makedirs(_OUT_DIR, exist_ok=True)
    return os.path.join(_OUT_DIR, name)


def cmd_inventory(args):
    from .inventory.run import run_inventory
    from .store import connect
    conn = connect(args.db)
    meta = run_inventory(args.zip, conn, args.workers)
    print("inventory done:", meta)


def cmd_manifest(args):
    from .inventory.manifest import build_manifest
    from .inventory.run import aggregate
    from .store import connect
    conn = connect(args.db)
    agg = aggregate(conn)
    m, xc = build_manifest(args.zip, args.cdb, args.strings, agg, conn,
                           _out("1-versions.md"), engine_dir=args.engine_dir)
    print("manifest done. aux 未解析:", len(xc["unresolved"]))


def cmd_report(args):
    from .inventory import auxcheck, gaps, reports
    from .inventory.manifest import ensure_build_matches
    from .inventory.run import aggregate, load_all
    from .store import connect, load_meta
    conn = connect(args.db)
    ensure_build_matches(conn, args.zip)
    agg_card = aggregate(conn, "card")
    agg_lib = aggregate(conn, "lib")
    agg_all = aggregate(conn)
    xc = auxcheck.check(list(load_all(conn)))
    agg_all["cross_script_uses"] = len(
        [u for u in xc["unresolved"] if u[3].startswith("cross_script")])
    meta = load_meta(conn)
    reports.structures_md(agg_card, agg_lib, meta, _out("2-structures.md"),
                          args.zip, args.db)
    reports.failures_md(conn, xc, _out("3-failures.md"), args.db)
    n_miss = gaps.gaps_md(agg_all, _out("4-gaps.md"), args.db)
    n_detail = reports.export_detail(conn, _OUT_DIR)
    print(f"report done. MISS={n_miss} 未解析依赖={len(xc['unresolved'])} "
          f"明细行={n_detail}")


def cmd_convert(args):
    from .convert.build import connect, run_build
    conn = connect(args.db)
    stats = run_build(args.zip, conn, args.workers)
    print("convert done:", stats)


def cmd_convert_report(args):
    import hashlib
    from .convert.build import connect
    from .convert.report import write_report
    conn = connect(args.db)
    with open(args.zip, "rb") as f:
        zip_hash = hashlib.sha256(f.read()).hexdigest()
    path, agg = write_report(conn, zip_hash, _CONVERT_OUT)
    c, a = agg["card"], agg["all"]
    print(f"convert-report done: {path} 卡片 {c['files']} "
          f"(失败 {c['fail']}, partial {c['partial']}) "
          f"库 {agg['lib']['files']} rt_det {a['rt_det']}")


def cmd_convert_ledger(args):
    import hashlib
    from .convert.build import connect
    from .convert.ledger import write_ledger
    conn = connect(args.db)
    with open(args.zip, "rb") as f:
        zip_hash = hashlib.sha256(f.read()).hexdigest()
    path, agg = write_ledger(conn, zip_hash, _CONVERT_OUT)
    c = agg["card"]
    print(f"convert-ledger done: {path} 明细行 {agg['rows']} "
          f"(complete {c['complete']}, partial {c['partial']}) "
          f"unexplained {sum(v for k, v in agg['cls'].items())}")




def main(argv=None):
    from .cli_phases import cmd_consume, cmd_wire_export, cmd_wire_report
    ap = argparse.ArgumentParser(prog="script_model")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p1 = sub.add_parser("inventory")
    p1.add_argument("--zip", default=_DEFAULT_ZIP)
    p1.add_argument("--db", default=_DEFAULT_DB)
    p1.add_argument("--workers", type=int, default=8)
    p1.set_defaults(fn=cmd_inventory)

    p2 = sub.add_parser("manifest")
    p2.add_argument("--zip", default=_DEFAULT_ZIP)
    p2.add_argument("--cdb", default=os.path.join(_ROOT, "cards.cdb"))
    p2.add_argument("--strings", default=os.path.join(_ROOT, "strings.conf"))
    p2.add_argument("--engine-dir", default=os.environ.get("SCRIPT_MODEL_ENGINE_DIR", _ENGINE_DIR_DEFAULT))
    p2.add_argument("--db", default=_DEFAULT_DB)
    p2.set_defaults(fn=cmd_manifest)

    p3 = sub.add_parser("report")
    p3.add_argument("--zip", default=_DEFAULT_ZIP)
    p3.add_argument("--db", default=_DEFAULT_DB)
    p3.set_defaults(fn=cmd_report)

    p4 = sub.add_parser("convert", help="③全池 V2 转换入库（v2.sqlite3）")
    p4.add_argument("--zip", default=_DEFAULT_ZIP)
    p4.add_argument("--db", default=os.path.join(_HERE, "_out", "v2.sqlite3"))
    p4.add_argument("--workers", type=int, default=8)
    p4.set_defaults(fn=cmd_convert)

    p5 = sub.add_parser("convert-report", help="③转换报告（docs/convert/build.md）")
    p5.add_argument("--zip", default=_DEFAULT_ZIP)
    p5.add_argument("--db", default=os.path.join(_HERE, "_out", "v2.sqlite3"))
    p5.set_defaults(fn=cmd_convert_report)

    p6 = sub.add_parser("convert-ledger", help="③完成率台账（ledger.md/tsv.gz）")
    p6.add_argument("--zip", default=_DEFAULT_ZIP)
    p6.add_argument("--db", default=os.path.join(_HERE, "_out", "v2.sqlite3"))
    p6.set_defaults(fn=cmd_convert_ledger)

    _CONSUME_DIR = os.path.join(_HERE, "docs", "consume")
    p7 = sub.add_parser("consume", help="④消费执行（76 条逐条状态报告）")
    p7.add_argument("--db", default=os.path.join(_HERE, "_out", "v2.sqlite3"))
    p7.add_argument("--baseline",
                    default=os.path.join(_CONSUME_DIR, "baseline.json"))
    p7.add_argument("--tsv", default=os.path.join(
        _CONSUME_DIR, "lib-created-effects.tsv"))
    p7.add_argument("--out", default=_CONSUME_DIR)
    p7.add_argument("--skip-scan", action="store_true",
                    help="跳过全池重数（R1/D1），仅 meta 快闸门")
    p7.set_defaults(fn=cmd_consume)

    _WIRE_DIR = os.path.join(_HERE, "docs", "wire")
    p8 = sub.add_parser("wire-report",
                        help="⑤最小评分接线差异报告（三类探针）")
    p8.add_argument("--db", default=os.path.join(_HERE, "_out", "v2.sqlite3"))
    p8.add_argument("--cdb", default=os.path.join(_ROOT, "cards.cdb"))
    p8.add_argument("--strings", default=os.path.join(_ROOT, "strings.conf"))
    p8.add_argument("--cards", default="12021072,10532969,1050684")
    p8.add_argument("--out", default=_WIRE_DIR)
    p8.set_defaults(fn=cmd_wire_report)

    p9 = sub.add_parser("wire-export",
                        help="全池原子导出：atoms/gaps/coverage/run 四件")
    p9.add_argument("--db", default=os.path.join(_HERE, "_out", "v2.sqlite3"))
    p9.add_argument("--out", default=os.path.join(_WIRE_DIR, "export"))
    p9.add_argument("--cards", default=None,
                    help="逗号分隔卡 id 子集（缺省=全池 13,221 卡+3 库）")
    p9.add_argument("--expect-build-zip-hash", default=None,
                    help="预期 meta.build_zip_hash（缺省=当前生产库值）")
    p9.add_argument("--evidence-bindings", default=None,
                    help="冻结 DESTROY 账本 bindings.csv（08c），供交叉核对")
    p9.set_defaults(fn=cmd_wire_export)

    args = ap.parse_args(argv)
    args.fn(args)


if __name__ == "__main__":
    main()
