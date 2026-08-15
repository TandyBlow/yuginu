import copy
import os
import re

from model.card import (
    Card, EffectMeta, TriggerCondition, get_trigger_condition,
    FrequencyRestriction, ActivationSource, AtomEffect,
)
from database.card_db import TYPE_NORMAL, TYPE_PENDULUM

from ._text_utils import _normalize_newlines, _filter_psct_notes
from ._preamble import _strip_preamble
from ._freq import _extract_cardname_frequency, _extract_selective_hard_opt, _apply_selective_hard_opt
from ._segment_group import _segment_text
from ._material import _extract_material_requirement
from ._pendulum import _extract_pendulum_text
from ._fallback import _apply_fallback_effects
from ._cardlevel_restriction import _extract_cardlevel_use_restriction
from ._declaration import extract_declaration_atoms
from ._cond_atoms import extract_cond_table_atoms
from ._support_atoms import extract_support_atoms
from ._head_atom import _effect_to_head_atom, _build_trigger_atom, _replace_effect
from ._freq_decl import finalize_effect_atoms
from ._metadata_atoms import build_metadata_atoms


# ===== 效果文本分段（入口） =====


def segment_card(card: Card) -> Card:
    """主入口：将卡片效果文本分段并解析为 EFFECT_HEAD + 粒度原子（单一平铺列表）。"""
    card = copy.copy(card)

    # 切割可能存在的灵摆文本
    if card.ctype & TYPE_PENDULUM:
        card.cdesc, card.cpend = _extract_pendulum_text(card)
        if card.ctype & TYPE_NORMAL:
            card.cdesc = ""
    elif card.ctype & TYPE_NORMAL:
        card.cdesc, card.cpend = "", ""
    else:
        card.cdesc, card.cpend = card.cdesc, ""

    # atomize_effect 返回单一平铺列表：声明原子（effect_id=0）排最前，其后每效果组 =
    # EFFECT_HEAD + 粒度原子。灵摆效果从灵摆区发动 → activation_source 覆盖（纯函数构造）。
    main_flat = atomize_effect(card, card.cdesc)
    pend_flat = atomize_effect(card, card.cpend, activation_source=ActivationSource.PENDULUM_ZONE)

    # 按 effect_id 分声明行/效果行
    main_decl = [a for a in main_flat if a.effect_id == 0]
    main_atoms = [a for a in main_flat if a.effect_id != 0]
    pend_decl = [a for a in pend_flat if a.effect_id == 0]
    pend_atoms = [a for a in pend_flat if a.effect_id != 0]

    decl_atoms = extract_declaration_atoms(card) + main_decl + pend_decl

    # SUMMON_RULE（Type 1 纯限制）与 USE_RESTRICTION 已是声明原子（_declaration.py 从
    # cdesc 提取），不再作为 row1(row2) 效果存在。此处按 head 的 trigger_condition 整组
    # 剔除（含 head 原子）。SKIP_DECL_FILTER=1 时跳过剔除（测试钩子：等价性对比需要旧效果）。
    _decl_triggers = (TriggerCondition.SUMMON_RULE, TriggerCondition.USE_RESTRICTION)

    def _filter_decl(atoms: list[AtomEffect]) -> list[AtomEffect]:
        _drop = {a.effect_id for a in atoms
                 if a.type == "EFFECT_HEAD"
                 and get_trigger_condition(a.declaration_payload) in _decl_triggers}
        return [a for a in atoms if a.effect_id not in _drop]

    if not os.environ.get('SKIP_DECL_FILTER'):
        main_atoms = _filter_decl(main_atoms)
        pend_atoms = _filter_decl(pend_atoms)

    # Step 4b: ACC COND 条件原子（_cond_table combined_text 扫描语义化）。需 ROW_MAIN 条件句
    # 精确复刻跨效果假阳性（如 18548966），须在效果解析+声明过滤后按同一 text 扫描。
    _main_metas = [a.declaration_payload for a in main_atoms if a.type == "EFFECT_HEAD"]
    decl_atoms = decl_atoms + extract_cond_table_atoms(card, _main_metas)
    decl_atoms = decl_atoms + extract_support_atoms(card)

    # 卡级声明原子 → 合成"声明 EffectMeta"（id=0，trigger=RITUAL_CONDITION）→ EFFECT_HEAD 进 row0。
    # extract_declaration_atoms 扫主+灵摆全文（卡级声明覆盖整卡）。detect_trigger 需读
    # 卡类型/卡名，card.cdesc/cpend 已写入。声明效果不经 atomize_effect 同步，手动补触发原子。
    decl_eff = EffectMeta(id=0, atoms=decl_atoms)
    decl_eff = _replace_effect(decl_eff, _trigger_condition=TriggerCondition.RITUAL_CONDITION)
    decl_eff = _replace_effect(decl_eff, atoms=decl_atoms + [_build_trigger_atom(decl_eff)])
    for i, a in enumerate(decl_eff.atoms):
        a.effect_id = 0
        a.seq = i
    decl_head = _effect_to_head_atom(decl_eff)
    decl_head.effect_id = 0
    decl_head.seq = -1

    # ceffects 行 = 平铺 AtomEffect（每效果组 EFFECT_HEAD + 粒度原子，effect_id 归组）。
    # 效果级字段在 head payload；消费方一律经 _effect_access 读。
    card.ceffects = [
        [decl_head] + decl_eff.atoms,   # 声明行：EFFECT_HEAD + 声明原子（effect_id=0）
        main_atoms,
        pend_atoms,
    ]
    return card


def atomize_effect(card: Card, text: str,
                   activation_source: ActivationSource | None = None) -> list[AtomEffect]:
    """统一处理器：完整文本 → 单一平铺原子列表（声明原子 effect_id=0 排最前，其后每效果组
    = EFFECT_HEAD + 粒度原子）。

    声明识别（剥离前）：素材行 → MATERIAL_REQUIREMENT 原子（payload=MaterialRequirement）；
    选择性/区域级频率 → 效果分段后按编号分配（key 0 区域级卡名频率作用该区全部效果）。
    效果：剥离声明（含卡名级频率句，_extract_cardname_frequency 只剥离不提取）后分段 +
    频率/触发原子同步（finalize_effect_atoms）。activation_source 覆盖作用于效果级字段。
    纯函数：不修改传入对象。
    """
    if not text.strip():
        return []

    text = _normalize_newlines(text)

    # 通常怪兽（TYPE_NORMAL）无效果文本，风味文本不进管线：类型分派在 segment_card
    # 已将其主效果文本置空（P37 · 灵摆通常怪兽仅解析灵摆段），此处无需再判类型。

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

    # 效果分段
    effects, numbered_effect_ids = _segment_text(card, text)

    effects = _apply_fallback_effects(card, effects, text)

    _sel_freq, _sel_shared = _apply_selective_hard_opt(effects, selective_hard_opts, numbered_effect_ids)

    # Fix A: 补卡级 USE_RESTRICTION 声明(§2.4.1.5 行1412)（返回新列表）
    effects = _extract_cardlevel_use_restriction(card, effects)
    # 频率/触发原子同步 + activation_source 覆盖
    new_effects = finalize_effect_atoms(effects, _sel_freq, _sel_shared, activation_source)

    # 声明原子（素材行，剥离前提取的 MaterialRequirement；灵摆文本无素材行恒空）
    decl_atoms = []
    if material_req is not None:
        decl_atoms.append(AtomEffect(type="MATERIAL_REQUIREMENT", declaration_payload=material_req))

    # 所属效果标签 + 效果内序号：原子自带归属/顺序（便于理解前后关系与归类）。
    # 声明原子归声明效果（effect_id=0）；效果原子归各自 EffectMeta.id，seq 为效果内 0 起。
    for eff in new_effects:
        for i, a in enumerate(eff.atoms):
            a.effect_id = eff.id
            a.seq = i
    for i, a in enumerate(decl_atoms):
        a.effect_id = 0
        a.seq = i

    # 单一平铺列表：声明原子 + 每效果组（EFFECT_HEAD + 元数据原子 + 粒度原子）
    flat: list[AtomEffect] = list(decl_atoms)
    for eff in new_effects:
        head = _effect_to_head_atom(eff)
        head.effect_id = eff.id
        head.seq = -1  # 组头标记（seq 打分期零消费）
        flat.append(head)
        flat.extend(build_metadata_atoms(eff, card))  # 元数据原子（effect_id 已在构造时设置）
        flat.extend(eff.atoms)
    return flat
