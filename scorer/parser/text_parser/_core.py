"""_core — 由 text_parser.py 拆出"""

import re
from typing import Dict, List, Optional
from model.card import (
    Card, Effect, TriggerCondition,
    FrequencyRestriction, ActivationSource, AtomEffect, TriggerDecl, MetaEffectType,
    OptionalAlternativeActivationCost, ConditionalChoiceUpgrade,
    ConditionalEffectGrant, CostAtom, MaterialCondition, MaterialConditionType,
    ScopeCondition,
    SummonMaterialCondition,
    RelationalConstraint, RelationalConstraintType,
    MaterialRequirement,
)

from parser.trigger_detector import (
    detect_trigger, detect_rule_declaration,
    spell_speed, timing_word, is_mandatory, is_quick_effect,
    frequency, targeting, trigger_constraint,
    build_compound_trigger, build_alternative_trigger,
    parse_effect_parts, classify_trigger_subject,
    restriction_duration,
)
from parser.atom_extractor import extract_atoms
from parser.scope_extractor import extract_scope
from parser.cost_extractor import extract_costs
from parser.lock_extractor import extract_locks
from parser.legacy_parser import apply_legacy_fallback
from parser.meta_effect_detector import detect_passive_meta_grant
from database.card_db import TYPE_NORMAL, TYPE_PENDULUM
from probability_tables import FREQUENCY

from ._text_utils import _normalize_newlines, _filter_psct_notes
from ._preamble import _strip_preamble
from ._freq import _extract_cardname_frequency, _extract_selective_hard_opt, _apply_selective_hard_opt
from ._segment_group import _segment_text
from ._effect import _parse_single_effect
from ._material import _extract_material_requirement
from ._post_activation import _extract_activation_source

from ._pendulum import _extract_pendulum_text
from ._fallback import _apply_fallback_effects
from ._cardlevel_restriction import _extract_cardlevel_use_restriction
from ._declaration import extract_declaration_atoms

T = TriggerCondition  # shorthand


# ===== 效果文本分段（入口） =====


def segment_effects(card: Card) -> List[Effect]:
    """主入口：将卡片效果文本分段并解析为Effect对象列表

    同时解析主效果文本(main_text)和灵摆效果(pendulum_text)

    文本分派（灵摆/通常判定用类型位 TYPE_PENDULUM/TYPE_NORMAL，不依赖 cplevel 刻度值）：
      灵摆效果怪兽：主效果=desc 剥灵摆段，灵摆效果=desc 内嵌段
      灵摆通常怪兽：无怪兽效果（P37），仅解析灵摆段
      非灵摆效果怪兽/魔陷：desc 整体作主效果文本
      非灵摆通常怪兽：风味文本非效果（P37），双双为空
    """
    # === 类型分派：决定主效果文本与灵摆效果文本 ===
    is_pendulum = card.ctype & TYPE_PENDULUM
    is_normal = card.ctype & TYPE_NORMAL
    if is_pendulum:
        text, pend_text = _extract_pendulum_text(card)
        if is_normal:
            text = ""  # 通常灵摆：风味文本不解析为怪兽效果
    elif is_normal:
        text, pend_text = "", ""
    else:
        text, pend_text = card.cdesc, ""

    # 拆分结果写回 Card：cdesc=主效果文本，cpend=灵摆效果文本
    # （通常怪兽 cdesc 置空：风味文本不解析为效果；原文仍在数据库 texts.desc，可随时重载）
    card.cdesc = text
    card.cpend = pend_text

    main_text_effects, material_req = _segment_effect_text(card, text)

    # === 解析灵摆效果文本 ===
    pendulum_effects = []
    if pend_text and pend_text.strip():
        pendulum_effects, _ = _segment_effect_text(card, pend_text.strip())
        # 标记为灵摆效果（从灵摆区发动）
        for pe in pendulum_effects:
            pe.activation_source = ActivationSource.PENDULUM_ZONE

    # 灵摆效果并入 ceffects 行2（2026-08-11 二维化，原独立字段 pendulum_effects 删除）

    # 卡级声明原子 → 合成"声明 Effect"（ceffects[0][0]，id=0 + trigger=RITUAL_CONDITION）。
    # ceffects 二维：行0=效果外原子，行1=主要效果，行2=灵摆效果。
    decl_atoms = extract_declaration_atoms(card.cdesc, card.cname, card.carchetypes)
    # P28: 素材要求 → MATERIAL_REQUIREMENT 声明原子（行0，payload=MaterialRequirement）。
    # 只取主效果文本的素材（灵摆文本无素材行）；原 Card.material_requirement 字段 2026-08-11 迁移至此。
    if material_req is not None:
        decl_atoms.append(AtomEffect(type="MATERIAL_REQUIREMENT", declaration_payload=material_req))
    decl_eff = Effect(id=0, atoms=decl_atoms)
    decl_eff._trigger_condition = TriggerCondition.RITUAL_CONDITION
    decl_eff.atoms.append(_build_trigger_atom(decl_eff))  # decl_eff 不经 _segment_effect_text 同步，手动补触发原子
    return [[decl_eff], main_text_effects, pendulum_effects]


def _segment_effect_text(card: Card, text: str) -> tuple[List[Effect], Optional[MaterialRequirement]]:
    """通用效果文本分段管线——主效果文本和灵摆效果文本共用。

    返回 (effects, material_req)：material_req 为主效果文本提取的素材需求（无→None）。
    2026-08-11：原 Card.material_requirement 字段迁移为随返回值上抛 → segment_effects
    合成 MATERIAL_REQUIREMENT 声明原子；灵摆调用返回的素材被忽略（素材行只在主效果文本）。
    """
    if not text:
        return [], None

    text = _normalize_newlines(text)

    # 通常怪兽（TYPE_NORMAL）无效果文本，风味文本不进管线：类型分派在 segment_effects
    # 已将其主效果文本置空（P37 · 灵摆通常怪兽仅解析灵摆段），此处无需再判类型。

    # 提取选择性HARD_OPT声明
    selective_hard_opts = _extract_selective_hard_opt(text)

    # §2.6: 提取卡名级发动次数限制前导句→存入card.frequency_restriction_source
    text = _extract_cardname_frequency(text, card)

    # P28: 提取素材需求结构化数据（在剥离前进行，因为剥离会移去素材行）
    material_req = _extract_material_requirement(text)

    text = _strip_preamble(text, card)

    # 在剥离前导句后进行频率限制行过滤，确保频率句位于行首（前导句可能和频率句在同一行）
    # 注意：必须先剥离「XX」降临 等行首前导文本（包括 降临 召唤条件行），
    # 否则其后的频率句因位于同一行首位置被 「占位」 而导致 freq_effect 等 ^-anchored 模式无法匹配。
    text = re.sub(r'「[^」]+」[^。，\n]*?降临[^。，\n]*[。，]?', '', text).strip()
    # 仪式魔法通用前导句（无「」字段引用）——"暗属性仪式怪兽的降临必需。" 等
    text = re.sub(r'[^。\n]*仪式怪兽[^。\n]*?降临必需[。，]?', '', text).strip()

    text = _filter_psct_notes(text)

    effects, numbered_effect_ids = _segment_text(card, text)

    effects = _apply_fallback_effects(card, effects, text)

    _apply_selective_hard_opt(effects, selective_hard_opts, numbered_effect_ids)

    # Fix A: 补卡级 USE_RESTRICTION 声明(§2.4.1.5 行1412)
    effects = _extract_cardlevel_use_restriction(card, effects)

    # 频率声明临时槽 → 乘数原子同步（2026-08-11：Effect.frequency_restriction 字段迁移为 FREQUENCY_RESTRICTION 原子）。
    # 覆盖三条设置路径：frequency() 逐效果判定 / _parse_choose_one 强制 CHOOSE_ONE / _apply_selective_hard_opt 选择性声明。
    # 2026-08-12 统一互斥组：_shared_opt_group_id 同时承担 CHOOSE_ONE(负key) 与 SHARED_OPT(正key) 两种检测模式的组身份，
    # 任一模式命中 → shared_effect_ids 写入原子（打分端按此统一分组聚合）。
    # None / NO_RESTRICTION 不建原子（= ×2.0 默认乘数，由 _aggregate_frequency 兜底）。
    _me_groups: Dict[int, list[int]] = {}
    for eff in effects:
        if eff._shared_opt_group_id is not None:
            _me_groups.setdefault(eff._shared_opt_group_id, []).append(eff.id)
    for eff in effects:
        _freq = eff._freq_decl
        if _freq is None or _freq == FrequencyRestriction.NO_RESTRICTION:
            continue
        shared_ids: list[int] = []
        if eff._shared_opt_group_id is not None:
            shared_ids = sorted(_me_groups.get(eff._shared_opt_group_id, []))
        eff.atoms.append(AtomEffect(
            type="FREQUENCY_RESTRICTION",
            base_value=FREQUENCY.get(_freq.name, 2.0),
            declaration_payload=_freq,
            is_multiplier=True,
            category="frequency",
            shared_effect_ids=shared_ids,
        ))

    # 触发声明 → TRIGGER_<NAME> 原子同步（2026-08-11：Effect._trigger_condition 字段迁移为触发原子）。
    # UNKNOWN 不建原子（= 无触发机制），get_trigger_condition 无原子时返回 UNKNOWN 兜底。
    for eff in effects:
        if eff._trigger_condition is None or eff._trigger_condition == TriggerCondition.UNKNOWN:
            continue
        eff.atoms.append(_build_trigger_atom(eff))

    return effects, material_req


def _build_trigger_atom(eff: Effect) -> AtomEffect:
    """构造效果的 TRIGGER_<NAME> 原子：从公共字段折叠整个触发家族进 TriggerDecl payload。

    主枚举编码在原子类型名（单真源）；payload 装 compound/alt/constraint/subject 等结构。
    """
    return AtomEffect(
        type="TRIGGER_" + eff._trigger_condition.name,
        base_value=0.0,
        is_meta=True,
        category="trigger",
        declaration_payload=TriggerDecl(
            compound_trigger=eff._compound_trigger,
            alternative_trigger=eff._alternative_trigger,
            alt_largest_window_enum=eff._alt_largest_window_enum,
            trigger_constraint=eff._trigger_constraint,
            trigger_subject=eff._trigger_subject,
            on_targeted_sub_type=eff._on_targeted_sub_type,
        ),
    )
