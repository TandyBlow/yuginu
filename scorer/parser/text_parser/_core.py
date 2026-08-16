import copy
import os

from model.card import (
    Card, EffectMeta, TriggerCondition,
    FrequencyRestriction, ActivationSource, AtomEffect,
)
from database.card_db import TYPE_NORMAL, TYPE_PENDULUM

from ._text_utils import _normalize_newlines
from ._freq import _apply_selective_hard_opt
from ._segment_group import _segment_text
from ._pendulum import _extract_pendulum_text
from ._fallback import _apply_fallback_effects
from ._cardlevel_restriction import _extract_cardlevel_use_restriction
from ._declaration import extract_declaration_atoms
from ._cond_atoms import extract_cond_table_atoms
from ._support_atoms import extract_support_atoms
from ._freq_decl import finalize_effect_atoms
from ._metadata_atoms import build_metadata_atoms
from ._role_order import order_effect_atoms
from ._region_decl import extract_region_declarations


# ===== 效果文本分段（入口） =====


def segment_card(card: Card) -> Card:
    """主入口：将卡片效果文本分段并解析为平铺原子（单一平铺列表）。"""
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

    # 四段：主声明 + 主效果、灵摆声明 + 灵摆效果。声明段（extract_region_declarations）产出
    # 声明原子 + selective_hard_opts（跨段喂效果段）+ 剥离后效果文本；效果段（atomize_effect）
    # 只处理剥离后的效果文本。声明进 ceffect[0]，主效果进 [1]，灵摆效果进 [2]。
    main_decl, main_sel, main_clean = extract_region_declarations(card, card.cdesc)
    pend_decl, pend_sel, pend_clean = extract_region_declarations(card, card.cpend)

    main_atoms, main_effects = atomize_effect(card, main_clean, selective_hard_opts=main_sel)
    pend_atoms, pend_effects = atomize_effect(card, pend_clean,
                                              activation_source=ActivationSource.PENDULUM_ZONE,
                                              selective_hard_opts=pend_sel)

    decl_atoms = extract_declaration_atoms(card) + main_decl + pend_decl

    # SUMMON_RULE（Type 1 纯限制）与 USE_RESTRICTION 已是声明原子（_declaration.py 从
    # cdesc 提取），不再作为 row1(row2) 效果存在。此处按 TRIGGER_<NAME> 原子整组剔除
    # （TRIGGER 原子已取代 EFFECT_HEAD payload 承载触发条件）。SKIP_DECL_FILTER=1 时跳过
    # 剔除（测试钩子：等价性对比需要旧效果）。
    _decl_triggers = {"TRIGGER_" + TriggerCondition.SUMMON_RULE.name,
                      "TRIGGER_" + TriggerCondition.USE_RESTRICTION.name}

    def _filter_decl(atoms: list[AtomEffect], effects: list[EffectMeta]) -> tuple[list[AtomEffect], list[EffectMeta]]:
        _drop = {a.effect_id for a in atoms if a.type in _decl_triggers}
        return ([a for a in atoms if a.effect_id not in _drop],
                [e for e in effects if e.id not in _drop])

    if not os.environ.get('SKIP_DECL_FILTER'):
        main_atoms, main_effects = _filter_decl(main_atoms, main_effects)
        pend_atoms, pend_effects = _filter_decl(pend_atoms, pend_effects)

    # Step 4b: ACC COND 条件原子（_cond_table combined_text 扫描语义化）。需 ROW_MAIN 条件句
    # 精确复刻跨效果假阳性（如 18548966），须在效果解析+声明过滤后按同一 text 扫描。
    # condition_text 从过滤后的 effects（EffectMeta）取，EFFECT_HEAD 已删除。
    decl_atoms = decl_atoms + extract_cond_table_atoms(card, main_effects)
    decl_atoms = decl_atoms + extract_support_atoms(card)

    # 卡级声明原子 → 直接平铺进 row0（effect_id=0，无 EffectMeta 载体）。
    # extract_declaration_atoms 扫主+灵摆全文（卡级声明覆盖整卡）。
    for i, a in enumerate(decl_atoms):
        a.effect_id = 0
        a.seq = i

    # ceffects 行 = 平铺 AtomEffect（effect_id 归组；元数据原子 is_meta 供 find_atom 读）。
    # 声明行=声明原子（effect_id=0）；行1/2=效果组平铺。
    card.ceffects = [
        decl_atoms,       # 声明行（effect_id=0）
        main_atoms,
        pend_atoms,
    ]
    return card


def atomize_effect(card: Card, text: str,
                   activation_source: ActivationSource | None = None,
                   selective_hard_opts: dict[int, FrequencyRestriction] | None = None,
                   ) -> tuple[list[AtomEffect], list[EffectMeta]]:
    """效果段处理：剥离后的效果文本 → (平铺原子列表, 效果组列表)。

    声明识别已由 extract_region_declarations 完成（素材行/前导句/频率句已剥离），
    本函数只做效果分段 + 频率/触发原子同步（finalize_effect_atoms）。
    selective_hard_opts 由声明段传入（跨段数据流：频率句在声明段、频率原子打在效果段），
    按编号分配到效果上；None=无选择性频率声明。activation_source 覆盖作用于效果级字段。
    纯函数：不修改传入对象。
    """
    if not text.strip():
        return [], []

    text = _normalize_newlines(text)

    # 效果分段
    effects, numbered_effect_ids = _segment_text(card, text)

    effects = _apply_fallback_effects(card, effects, text)

    _sel_freq, _sel_shared = _apply_selective_hard_opt(effects, selective_hard_opts or {}, numbered_effect_ids)

    # Fix A: 补卡级 USE_RESTRICTION 声明(§2.4.1.5 行1412)（返回新列表）
    effects = _extract_cardlevel_use_restriction(card, effects)
    # 频率/触发原子同步 + activation_source 覆盖
    new_effects = finalize_effect_atoms(effects, _sel_freq, _sel_shared, activation_source)

    # 所属效果标签：效果原子归各自 EffectMeta.id。
    # 效果内序号由 order_effect_atoms 按文本序角色重排后重标（seq=文本序位置）。
    for eff in new_effects:
        for a in eff.atoms:
            a.effect_id = eff.id

    # 单一平铺列表：每效果组（元数据原子 + 粒度原子，按文本序语义角色重排，2026-08-16 阶段A）。
    flat: list[AtomEffect] = []
    for eff in new_effects:
        flat.extend(order_effect_atoms(build_metadata_atoms(eff, card) + eff.atoms))
    return flat, new_effects
