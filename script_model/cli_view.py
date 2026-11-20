# -*- coding: utf-8 -*-
"""cli_view — 查看/测量类子命令入口（全池预览、逐脚本查看件）。

只做参数到库函数的转接与退出码映射；实现留在 wire/closure_pool.py 与
wire/card_view.py。输入闸拒绝（总账缺件/漂移）→ exit 2，不产半件。
"""
import json
import sys


def _wanted(spec):
    paths = {p.strip() for p in (spec or '').split(',') if p.strip()}
    return paths or None


def _gate(label):
    from .wire.closure_inputs import resolve_ledger
    try:
        resolve_ledger()
    except ValueError as exc:
        print(f"{label} REFUSED: {exc}")
        sys.exit(2)


def cmd_wire_pool_preview(args):
    """全池认领预览（测量）：exit 0=写出摘要。"""
    from .wire.closure_pool import preview
    _gate('wire-pool-preview')
    summary = preview(args.out, _wanted(args.paths))
    print(f"wire-pool-preview done: {json.dumps(summary, sort_keys=True)}")
    sys.exit(0)


def cmd_wire_card_view(args):
    """逐脚本查看件：exit 0=写出。"""
    from .wire.card_view import view_cards
    _gate('wire-card-view')
    summary = view_cards(args.out, _wanted(args.paths),
                         delivery=args.delivery or None,
                         acceptance=getattr(args, 'acceptance', '') or None)
    print(f"wire-card-view done: {summary}")
    sys.exit(0)
