# -*- coding: utf-8 -*-
"""cli — script_model 命令行入口。

用法（.venv-scriptmodel 环境，仓库根执行）：
  python -m script_model.cli inventory --zip <script.zip> [--db <sqlite>] [--workers 8]
  python -m script_model.cli manifest  --zip <script.zip> --cdb cards.cdb --strings strings.conf
  python -m script_model.cli report    [--db <sqlite>]

产物默认写入 script_model/docs/inventory/：
  1-versions.md / 2-structures.md / 3-failures.md / 4-gaps.md
"""
import argparse
import io
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.environ.get("YUGINU_ROOT") or os.path.abspath(os.path.join(_HERE, ".."))
_DEFAULT_DB = os.path.join(_HERE, "_out", "inventory.sqlite3")
_OUT_DIR = os.path.join(_HERE, "docs", "inventory")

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
    m, unconfirmed = build_manifest(args.zip, args.cdb, args.strings, agg, conn,
                                    _out("1-versions.md"))
    print("manifest done. 库外引用脚本:", len(unconfirmed))


def cmd_report(args):
    from .inventory.gaps import gaps_md
    from .inventory.reports import failures_md, structures_md
    from .inventory.manifest import aux_crosscheck
    from .inventory.run import aggregate
    from .store import connect, load_meta
    conn = connect(args.db)
    agg = aggregate(conn)
    meta = load_meta(conn)
    structures_md(agg, meta, _out("2-structures.md"), args.zip, args.db)
    xc = aux_crosscheck(args.zip, agg, conn)
    failures_md(conn, xc["unconfirmed"], _out("3-failures.md"), args.db)
    n_miss = gaps_md(agg, _out("4-gaps.md"), args.db)
    print(f"report done. MISS 缺口: {n_miss}")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="script_model")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p1 = sub.add_parser("inventory")
    p1.add_argument("--zip", default="D:/software/MDPro3/Data/script.zip")
    p1.add_argument("--db", default=_DEFAULT_DB)
    p1.add_argument("--workers", type=int, default=8)
    p1.set_defaults(fn=cmd_inventory)

    p2 = sub.add_parser("manifest")
    p2.add_argument("--zip", default="D:/software/MDPro3/Data/script.zip")
    p2.add_argument("--cdb", default=os.path.join(_ROOT, "cards.cdb"))
    p2.add_argument("--strings", default=os.path.join(_ROOT, "strings.conf"))
    p2.add_argument("--db", default=_DEFAULT_DB)
    p2.set_defaults(fn=cmd_manifest)

    p3 = sub.add_parser("report")
    p3.add_argument("--zip", default="D:/software/MDPro3/Data/script.zip")
    p3.add_argument("--db", default=_DEFAULT_DB)
    p3.set_defaults(fn=cmd_report)

    args = ap.parse_args(argv)
    args.fn(args)


if __name__ == "__main__":
    main()
