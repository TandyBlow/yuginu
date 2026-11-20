# -*- coding: utf-8 -*-
"""script_model.wire — ⑤最小评分接线：V2 装配 → 评分输入记录 + 文本侧差异报告。

wire-export 映射十二族调用/协议记录；wire-report 文本对齐仍限回复（LP_RECOVER）、
去除（DESTROY）、检索（SEARCH）三类探针。映射只产出语义位，**不携带
base_value 与权重**——评分参数仍归评分层（scorer/probability_tables）。
未知数量记 None 不默认 1（与 V2 纪律一致）。
"""
from .capabilities import WIRED_TYPES
from .map import map_script
from .report import build_report, write_report

__all__ = ["map_script", "WIRED_TYPES", "build_report", "write_report"]
