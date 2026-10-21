# -*- coding: utf-8 -*-
"""script_model.consume — ④消费层：读 V2 执行装配，产出派生结果与逐条状态。

公开入口：
- report.run_consume(conn, baseline, tsv_in, out_dir) — 闸门→76 条消费→报告；
- interp.Interp(script, registry).run() — 单卡直线装配执行（C1–C6/R2–R4/D2–D3）；
- helpers.LibRegistry — 三库注册表（L14 哈希拒绝；首批仅 grave_check 放行）。
派生结果与原 JSON 分离；不改③ status/unexplained_ids，不回填③记录。
"""
from .helpers import LibRefused, LibRegistry
from .interp import Interp
from .report import GateFail, run_consume
from .runner import classify, consume_card, consume_rows, load_rows

__all__ = ["LibRegistry", "LibRefused", "Interp", "GateFail", "run_consume",
           "classify", "consume_card", "consume_rows", "load_rows"]
