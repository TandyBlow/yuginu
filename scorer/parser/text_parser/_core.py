import dataclasses
import os
import re
from typing import Dict, List, Optional
from model.card import (
    Card, Effect, TriggerCondition, get_trigger_condition,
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


def segment_card(card: Card) -> Card:
    """主入口：将卡片效果文本分段并解析为 Effect 对象。

    返回【新 Card】——dataclasses.replace 填充 cdesc/cpend/frequency_restriction_source/
    ceffects，不修改传入 card。调用方须取返回值（如 deck = [segment_card(c) for c in deck]）。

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
            text = ""  
    elif is_normal:
        text, pend_text = "", ""
    else:
        text, pend_text = card.cdesc, ""

    # 不再写回 card：cdesc/cpend 随返回值新 Card 落库
    # （通常怪兽 cdesc 置空：风味文本不解析为效果；原文仍在数据库 texts.desc，可随时重载）

    # 主/灵摆各拆一次：声明段（素材/频率/前导声明）与效果段（剥离后效果文本）同时产出。
    main_req, main_opts, main_eff_text, main_freq = _prepare_segment(card, text)
    pend_req, pend_opts, pend_eff_text, pend_freq = _prepare_segment(card, pend_text)
    if pend_freq:
        main_freq = pend_freq  # 灵摆区卡名频率覆盖主区（保持后写覆盖语义）
    # 段3 灵摆声明：区域级卡名频率 → 作用全部灵摆效果（key 0）。
    # 只识别"灵摆效果"句，避免误作用主行"这个卡名的效果1回合只能使用1次"（主行卡名频率为既有留白）。
    if re.search(r'(?:这个卡名的|「[^」]+」的)灵摆效果1回合只能使用1次', pend_text):
        pend_opts[0] = FrequencyRestriction.HARD_OPT_CARDNAME

    # 4 段：主声明/主效果/灵摆声明/灵摆效果。
    # 声明段（段1/3）→ 行0 声明原子；效果段（段2/4）→ 行1/行2 效果。
    decl_atoms = []
    main_text_effects = []
    pendulum_effects = []
    for name, kind, req, eff_text, opts in (
        ("主声明",   "decl", main_req,   None,          None),
        ("主效果",   "eff",  None,       main_eff_text, main_opts),
        ("灵摆声明", "decl", pend_req,   None,          None),
        ("灵摆效果", "eff",  None,       pend_eff_text, pend_opts),
    ):
        if kind == "decl":
            # P28: 素材要求 → MATERIAL_REQUIREMENT 声明原子（行0）。灵摆文本无素材行。
            if req is not None:
                decl_atoms.append(AtomEffect(type="MATERIAL_REQUIREMENT", declaration_payload=req))
        else:
            effs = atomize_effect(card, eff_text, opts)
            if name == "灵摆效果":
                # 标记为灵摆效果（从灵摆区发动）——构造新副本，不改 atomize_effect 返回对象
                effs = [_replace_effect(e, activation_source=ActivationSource.PENDULUM_ZONE) for e in effs]
            if name == "主效果":
                main_text_effects = effs
            else:
                pendulum_effects = effs
    cardname_freq = main_freq

    # 卡级声明原子 → 合成"声明 Effect"（ceffects[0][0]，id=0 + trigger=RITUAL_CONDITION）。
    # ceffects 二维：行0=效果外原子，行1=主要效果，行2=灵摆效果。
    # extract_declaration_atoms 扫主+灵摆全文（卡级声明覆盖整卡）。detect_trigger 需读
    # 卡类型/卡名，故用 cdesc/cpend 已填充的处理副本（纯读，不改原 card）。卡名频率随新 Card 落库。
    _parsed = dataclasses.replace(card, cdesc=text, cpend=pend_text)
    decl_atoms = extract_declaration_atoms(_parsed) + decl_atoms
    # 2026-08-13 迁移：SUMMON_RULE（Type 1 纯限制）与 USE_RESTRICTION 已是声明原子
    # （_declaration.py 从 cdesc 提取，见 CANNOT_SPECIAL_SUMMON_EXCEPT_OWN_METHOD /
    # USE_RESTRICTION），不再作为 row1(row2) 效果存在。消费方已迁移为读声明原子，
    # 此处从主/灵摆效果行剔除残留的这两种 trigger 效果。
    _decl_triggers = (TriggerCondition.SUMMON_RULE, TriggerCondition.USE_RESTRICTION)
    # SKIP_DECL_FILTER=1 时跳过剔除（测试钩子：等价性对比需要旧 row1 效果）
    if not os.environ.get('SKIP_DECL_FILTER'):
        main_text_effects = [e for e in main_text_effects if get_trigger_condition(e) not in _decl_triggers]
        pendulum_effects = [e for e in pendulum_effects if get_trigger_condition(e) not in _decl_triggers]
    decl_eff = Effect(id=0, atoms=decl_atoms)
    # decl_eff 不经 atomize_effect 同步，手动补触发原子；纯函数构造副本
    decl_eff = _replace_effect(decl_eff, _trigger_condition=TriggerCondition.RITUAL_CONDITION)
    decl_eff = _replace_effect(decl_eff, atoms=decl_eff.atoms + [_build_trigger_atom(decl_eff)])

    # 返回新 Card（不修改传入 card）：填充 cdesc/cpend/卡名频率/ceffects。
    return dataclasses.replace(card, cdesc=text, cpend=pend_text,
                               frequency_restriction_source=cardname_freq,
                               ceffects=[[decl_eff], main_text_effects, pendulum_effects])


def _prepare_segment(card: Card, text: str) -> tuple[Optional[MaterialRequirement], dict, str, str]:
    """声明提取 + 剥离：提取素材/频率/前导声明，返回 (material_req, selective_hard_opts, effect_text, cardname_freq)。

    从 atomize_effect 拆出的"声明活"：在效果分段前剥离非效果性前导声明（素材行/召唤条件/
    规则声明/频率句/仪式句），只把剥离后的效果文本交给 atomize_effect 分段。
    cardname_freq 为卡名级发动次数限制提取结果（无→""），不写 card，由调用方写入。
    """
    if not text:
        return None, {}, "", ""

    text = _normalize_newlines(text)

    # 通常怪兽（TYPE_NORMAL）无效果文本，风味文本不进管线：类型分派在 segment_card
    # 已将其主效果文本置空（P37 · 灵摆通常怪兽仅解析灵摆段），此处无需再判类型。

    # 提取选择性HARD_OPT声明
    selective_hard_opts = _extract_selective_hard_opt(text)

    # §2.6: 提取卡名级发动次数限制前导句→返回 (text, cardname_freq)，不写 card
    text, cardname_freq = _extract_cardname_frequency(text, card)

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

    return material_req, selective_hard_opts, text, cardname_freq


def atomize_effect(card: Card, text: str, selective_hard_opts: dict) -> list[Effect]:
    """纯效果分段：输入剥离声明后的效果文本，输出全新 Effect 列表。

    声明活（素材/频率/前导句/仪式句）已由 _prepare_segment 上提；此处只做效果分段 +
    频率/触发原子同步。纯函数：不修改传入 effect，原子同步构造新 Effect 副本返回。
    """
    if not text.strip():
        return []

    effects, numbered_effect_ids = _segment_text(card, text)

    effects = _apply_fallback_effects(card, effects, text)

    _sel_freq, _sel_shared = _apply_selective_hard_opt(effects, selective_hard_opts, numbered_effect_ids)

    # Fix A: 补卡级 USE_RESTRICTION 声明(§2.4.1.5 行1412)（返回新列表）
    effects = _extract_cardlevel_use_restriction(card, effects)

    # 频率声明 → FREQUENCY_RESTRICTION 乘数原子。
    # 优先级：选择性声明（_sel_freq，覆盖 _segment_text 构造期槽值）> _segment_text 内
    # _effect_props 逐效果 frequency() / _choose_one 强制 CHOOSE_ONE（eff._freq_decl 槽）。
    # 互斥组：_shared_opt_group_id 同时承担 CHOOSE_ONE(负key，构造期槽) 与 SHARED_OPT
    # (正key，_sel_shared) 两种检测模式的组身份，任一命中 → shared_effect_ids 写入原子。
    # None / NO_RESTRICTION 不建原子（= ×2.0 默认乘数，由 _aggregate_frequency 兜底）。
    freq_decls: Dict[int, FrequencyRestriction] = {}
    shared_groups: Dict[int, int] = {}
    for eff in effects:
        sel_freq = _sel_freq.get(eff.id)
        if sel_freq is not None:
            freq_decls[eff.id] = sel_freq
            if sel_freq == FrequencyRestriction.SHARED_OPT and eff.id in _sel_shared:
                shared_groups[eff.id] = _sel_shared[eff.id]
        elif eff._freq_decl is not None:
            freq_decls[eff.id] = eff._freq_decl
        if eff._shared_opt_group_id is not None:
            # 构造期槽（choose_one 负 key）仅在无选择性 SHARED_OPT 组时生效
            shared_groups.setdefault(eff.id, eff._shared_opt_group_id)
    _me_groups: Dict[int, list[int]] = {}
    for eid, gid in shared_groups.items():
        _me_groups.setdefault(gid, []).append(eid)

    new_effects = []
    for eff in effects:
        _freq = freq_decls.get(eff.id)
        if _freq is not None and _freq != FrequencyRestriction.NO_RESTRICTION:
            shared_ids: list[int] = []
            gid = shared_groups.get(eff.id)
            if gid is not None:
                shared_ids = sorted(_me_groups.get(gid, []))
            eff = _replace_effect(eff, atoms=eff.atoms + [AtomEffect(
                type="FREQUENCY_RESTRICTION",
                base_value=FREQUENCY.get(_freq.name, 2.0),
                declaration_payload=_freq,
                is_multiplier=True,
                category="frequency",
                shared_effect_ids=shared_ids,
            )])
        # 触发声明 → TRIGGER_<NAME> 原子同步（UNKNOWN 不建原子 = 无触发机制，
        # get_trigger_condition 无原子时返回 UNKNOWN 兜底）
        if eff._trigger_condition is not None and eff._trigger_condition != TriggerCondition.UNKNOWN:
            eff = _replace_effect(eff, atoms=eff.atoms + [_build_trigger_atom(eff)])
        new_effects.append(eff)

    return new_effects


def _replace_effect(eff: Effect, **kw) -> Effect:
    """复制 Effect（保留 init=False 私有槽，dataclasses.replace 会丢）并更新字段。纯函数，不改原对象。"""
    new = Effect.__new__(Effect)
    new.__dict__ = dict(eff.__dict__)
    for k, v in kw.items():
        setattr(new, k, v)
    return new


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
