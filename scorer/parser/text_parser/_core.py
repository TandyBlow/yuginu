"""_core — 由 text_parser.py 拆出"""

from database.card_db import TYPE_MONSTER
import re
from typing import Dict, List, Optional
from model.card import (
    Card, Effect, TriggerCondition,
    FrequencyRestriction, ActivationSource, AtomEffect, MetaEffectType,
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

from ._text_utils import _normalize_newlines, _filter_psct_notes
from ._preamble import _strip_preamble
from ._freq import _extract_cardname_frequency, _extract_selective_hard_opt, _apply_selective_hard_opt
from ._segment_group import _segment_text
from ._effect import _parse_single_effect
from ._material import _extract_material_requirement
from ._post_activation import _extract_activation_source

from ._pendulum import _extract_pendulum_text
from ._stat_resolution import _detect_stat_resolution_path
from ._fallback import _apply_fallback_effects
from ._cardlevel_restriction import _extract_cardlevel_use_restriction

T = TriggerCondition  # shorthand


# P37: 通常怪兽风味文本关键词预扫描（框架 §2.6）
# 命中任意一个效果关键词 → 视为疑似效果文本（保留审查机会），否则按风味文本跳过Effect生成
_NORMAL_FLAVOR_PRESCAN_RE = re.compile(
    r'[①②③④⑤⑥⑦⑧⑨⑩]|\d+[.、]|'
    r'时|场合|之际|才能发动|特殊召唤|从卡组|无效|破坏|除外|送去墓地|加入手卡|'
    r'抽|攻击力|守备力|封锁|不能|只要[^。，\n]{0,30}在[^。，\n]{0,20}存在'
)


# ===== 效果文本分段（入口） =====


def segment_effects(card: Card) -> List[Effect]:
    """主入口：将卡片效果文本分段并解析为Effect对象列表

    同时解析怪兽效果(monster_text)和灵摆效果(pendulum_text)

    检测并填充stat_resolution_path（"?" ATK/DEF的状态解析链路）
    """
    # === 解析怪兽效果文本 ===
    text = _extract_pendulum_text(card)

    monster_effects = _segment_effect_text(card, text, ActivationSource.MONSTER_TEXT)

    # === P57-ARCH-1: 解析灵摆效果文本 ===
    pendulum_effects = []
    if card.pendulum_effect and card.pendulum_effect.strip():
        pendulum_effects = _segment_effect_text(card, card.pendulum_effect.strip(), ActivationSource.PENDULUM_TEXT)
        # 标记为灵摆效果
        for pe in pendulum_effects:
            pe.activation_source = ActivationSource.PENDULUM_ZONE
            pe.source = "PENDULUM_TEXT"

    # 灵摆效果存入Card.pendulum_effects独立字段
    card.pendulum_effects = pendulum_effects

    # §2.4.1.7: 计算requires_normal_summon
    # 以下效果使卡片不占通召权（spec §4.1.1 line 8266-8276）:
    #   (a) IGNITION_FROM_HAND trigger_condition
    #   (b) isd_modifier="can_activate_from_hand"
    #   (c) 任何效果包含 SS_SELF_FROM_HAND 原子且 source_locations 含 HAND
    all_eff = monster_effects + pendulum_effects

    has_ignition_from_hand = any(
        e.trigger_condition == TriggerCondition.IGNITION_FROM_HAND
        or getattr(e, 'isd_modifier', '') == "can_activate_from_hand"
        for e in all_eff
    )
    has_ss_self_from_hand = any(
        a.type == "SS_SELF_FROM_HAND" and "HAND" in a.source_locations
        for e in all_eff for a in e.atoms
    )
    # P10/P15修复: 灵摆怪兽可通过放置到灵摆区出场（不占通召权）
    is_pendulum = card.pendulum_scale is not None
    card.requires_normal_summon = not (has_ignition_from_hand or has_ss_self_from_hand or is_pendulum)

    # === P53-ARCH-7: stat_resolution_path检测 ===
    # 当ATK/DEF为"?"（raw=-2或None）时，扫描效果文本确定真实数值
    if card.atk is None and card.card_type & TYPE_MONSTER:
        _detect_stat_resolution_path(card, monster_effects, pendulum_effects)

    return monster_effects


def _segment_effect_text(card: Card, text: str, src: ActivationSource = ActivationSource.MONSTER_TEXT) -> List[Effect]:
    """通用效果文本分段管线——怪兽效果和灵摆效果共用"""
    if not text:
        return []

    text = _normalize_newlines(text)

    # P37: 通常怪兽风味文本关键词预扫描（框架 §2.6）
    # 风味文本（如"用神圣之力守护弱者"）不含效果关键词 → 跳过Effect生成（effects=[]）；
    # 若命中任意关键词（极罕见——如比喻描述含"破坏"等词）→ 照常分段，
    # 但强制 trigger_condition = UNKNOWN，交由原子提取决定，至少保留审查机会
    _normal_flavor_prescan_hit = False
    if card.card_type & TYPE_NORMAL and src == ActivationSource.MONSTER_TEXT:
        if not _NORMAL_FLAVOR_PRESCAN_RE.search(text):
            return []
        _normal_flavor_prescan_hit = True

    # P??-FIX: Pendulum Normal Monsters with flavor text (marked by 【怪兽描述】)
    # treat them like Normal Monsters — return 0 monster effects.
    if (card.card_type & TYPE_PENDULUM
        and src == ActivationSource.MONSTER_TEXT
        and '【怪兽描述】' in text):
        return []

    # 提取选择性HARD_OPT声明
    selective_hard_opts = _extract_selective_hard_opt(text)

    # §2.6: 提取卡名级发动次数限制前导句→存入card.frequency_restriction_source
    text = _extract_cardname_frequency(text, card)

    # P28: 提取素材需求结构化数据→存入card.material_requirement（在剥离前进行，因为剥离会移去素材行）
    card.material_requirement = _extract_material_requirement(text)

    text = _strip_preamble(text, card)

    # 在剥离前导句后进行频率限制行过滤，确保频率句位于行首（前导句可能和频率句在同一行）
    # 注意：必须先剥离「XX」降临 等行首前导文本（包括 降临 召唤条件行），
    # 否则其后的频率句因位于同一行首位置被 「占位」 而导致 freq_effect 等 ^-anchored 模式无法匹配。
    text = re.sub(r'「[^」]+」[^。，\n]*?降临[^。，\n]*[。，]?', '', text).strip()
    # 仪式魔法通用前导句（无「」字段引用）——"暗属性仪式怪兽的降临必需。" 等
    text = re.sub(r'[^。\n]*仪式怪兽[^。\n]*?降临必需[。，]?', '', text).strip()

    text = _filter_psct_notes(text)

    effects = _segment_text(card, text)

    effects = _apply_fallback_effects(card, effects, text)

    _apply_selective_hard_opt(effects, selective_hard_opts)

    # Fix A: 补卡级 USE_RESTRICTION 声明(§2.4.1.5 行1412)
    effects = _extract_cardlevel_use_restriction(card, effects)

    # P37: 通常怪兽命中关键词 → 强制 trigger_condition = UNKNOWN（保留审查机会，框架 §2.6）
    if _normal_flavor_prescan_hit:
        for e in effects:
            e.trigger_condition = TriggerCondition.UNKNOWN

    return effects
