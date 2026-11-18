# -*- coding: utf-8 -*-
"""correspondence_controls — 负控制入口：四类造错 + 一处位置错配，全部先写预期后跑。

控制只改输入副本，不改判据；每项报告「构造 / 独立预期 / 实测出口 / 是否捕获 / 归因」。
"""
from . import correspondence_controls_content as content
from . import correspondence_controls_position as position

CONTROLS = (content.drop_record, content.wrong_arg, content.wrong_target,
            content.record_ptr, content.record_sha, content.struct_payload,
            content.extra_record,
            position.extra_row, position.moved_row, position.duplicate_row,
            position.row_sha, position.enumeration_anchor)


def run_controls(model):
    return [control(model) for control in CONTROLS]
