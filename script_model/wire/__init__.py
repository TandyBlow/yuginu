# -*- coding: utf-8 -*-
"""script_model.wire — ⑤最小评分接线：V2 装配 → 评分输入记录 + 文本侧差异报告。

范围（评审排定）：回复（LP_RECOVER）、去除（DESTROY）、检索（SEARCH）各以
真实卡落地；映射只产出语义位（类型/数量/来源区域/调用位置），**不携带
base_value 与权重**——评分参数仍归评分层（scorer/probability_tables）。
未知数量记 None 不默认 1（与 V2 纪律一致）。
"""
from .map import map_script, WIRED_TYPES
from .report import build_report, write_report

__all__ = ["map_script", "WIRED_TYPES", "build_report", "write_report"]
