"""_region_decl — 区域声明识别阶段（自 _core.atomize_effect 提出，纯搬移）。

atomize_effect 拆分为"声明识别 + 效果分段"两阶段后，本模块承担声明识别：
输入某区域（主 cdesc / 灵摆 cpend）完整文本，产出声明原子（MATERIAL_REQUIREMENT）、
供效果段消费的 selective_hard_opts，以及剥离后的效果文本。顺序与正则逐字不变。
"""

import re

from model.card import AtomEffect, FrequencyRestriction

from ._text_utils import _normalize_newlines, _filter_psct_notes
from ._preamble import _strip_preamble
from ._freq import _extract_cardname_frequency, _extract_selective_hard_opt
from ._material import _extract_material_requirement


def extract_region_declarations(card, text) -> tuple[list[AtomEffect], dict[int, FrequencyRestriction], str]:
    """声明识别阶段。返回 (声明原子, selective_hard_opts, 剥离后效果文本)。

    声明识别必须在剥离前进行：剥离会移去素材行/频率句。selective_hard_opts 是
    频率声明（如"这个卡名的①②的效果1回合只能使用1次"），需传给效果段的
    atomize_effect 打到编号效果上（跨段数据流）。
    """
    if not text.strip():
        return [], {}, text

    text = _normalize_newlines(text)

    # 声明识别（必须在剥离前进行，剥离会移去素材行/频率句）
    selective_hard_opts = _extract_selective_hard_opt(text)
    text = _extract_cardname_frequency(text)
    material_req = _extract_material_requirement(text)

    text = _strip_preamble(text, card)
    # 在剥离前导句后进行频率限制行过滤，确保频率句位于行首（前导句可能和频率句在同一行）
    # 注意：必须先剥离「XX」降临 等行首前导文本（包括 降临 召唤条件行），
    # 否则其后的频率句因位于同一行首位置被 「占位」 而导致 freq_effect 等 ^-anchored 模式无法匹配。
    text = re.sub(r'「[^」]+」[^。，\n]*?降临[^。，\n]*[。，]?', '', text).strip()
    # 仪式魔法通用前导句（无「」字段引用）——"暗属性仪式怪兽的降临必需。" 等
    text = re.sub(r'[^。\n]*仪式怪兽[^。，\n]*?降临必需[。，]?', '', text).strip()
    text = _filter_psct_notes(text)

    decl = []
    if material_req is not None:
        decl.append(AtomEffect(type="MATERIAL_REQUIREMENT", declaration_payload=material_req))
    return decl, selective_hard_opts, text
