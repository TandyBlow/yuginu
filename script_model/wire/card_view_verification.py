# -*- coding: utf-8 -*-
"""card_view_verification — 把 `slice_stage.script_verification` 接到查看件。

`slice_stage` 在 `script_model/docs/wire` 下，只有把该目录放进 `PYTHONPATH`
才可导入。缺它时本节明确写「跳过」，不假装核验过。
"""
MESSAGE = ('- 没有安装 `slice_stage`（需要 `PYTHONPATH=script_model/docs/wire`），'
           '本节跳过；不代表核验通过。')


def section(path, delivery, source_text, acceptance=None):
    try:
        from slice_stage import script_verification as impl
    except ModuleNotFoundError:
        return ['', '## 8. 独立核验（受检字段）', '', MESSAGE]
    lines = impl.section(path, delivery, source_text)
    if acceptance:
        lines += impl.acceptance_section(path, acceptance)
    return lines
