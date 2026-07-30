"""_core — 由 text_parser.py 拆出"""

import re
from typing import Dict, List, Optional
from model.card import (
    Card, CardType, MonsterType, SpellType, Effect, TriggerCondition,
    FrequencyRestriction, ActivationSource, AtomEffect, MetaEffectType,
    OptionalAlternativeActivationCost, ConditionalChoiceUpgrade,
    ConditionalEffectGrant, CostAtom, MaterialCondition, MaterialConditionType,
    ScopeCondition,
    SummonMaterialCondition,
    RelationalConstraint, RelationalConstraintType,
    MaterialRequirement,
)
T = TriggerCondition  # shorthand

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

from ._text_utils import _normalize_newlines, _filter_psct_notes
from ._preamble import _strip_preamble
from ._freq import _extract_cardname_frequency, _extract_selective_hard_opt, _apply_selective_hard_opt
from ._segment_group import _segment_text
from ._effect import _parse_single_effect
from ._material import _extract_material_requirement
from ._post_activation import _extract_activation_source

T = TriggerCondition  # shorthand

# ===== 效果文本分段（入口） =====


def segment_effects(card: Card) -> List[Effect]:

    """主入口：将卡片效果文本分段并解析为Effect对象列表

    P57-ARCH-1: 同时解析怪兽效果(monster_text)和灵摆效果(pendulum_text)

    P53-ARCH-7: 检测并填充stat_resolution_path（"?" ATK/DEF的状态解析链路）

    """

    # === 解析怪兽效果文本 ===

    text = card.effect_text.strip()

    # P??-FIX: For pendulum monsters, extract pendulum effect from desc

    # (DB str1/pendulum_effect field is often empty or contains garbage)

    # The desc format for pendulum monsters is:

    #   ←N 【灵摆】 N→\r?\n{pendulum_effect}\r?\n【怪兽效果】\r?\n{monster_effect}

    if card.pendulum_scale is not None and '【怪兽效果】' in text:

        pend_match = re.search(

            r'←\s*\d+\s*【[^】]+】\s*\d+\s*→\s*\r?\n(.*?)\r?\n【怪兽效果】',

            text, re.DOTALL

        )

        if pend_match:

            extracted = pend_match.group(1).strip()

            if extracted:

                # Only override DB pendulum_effect if empty or doesn't look

                # like a proper numbered effect text (contains ①-⑳)

                if not card.pendulum_effect or not re.search(r'[\u2460-\u2473]', card.pendulum_effect):

                    card.pendulum_effect = extracted

            # Remove pendulum section from monster text so it doesn't get

            # parsed as a monster effect

            text = re.sub(

                r'←\s*\d+\s*【[^】]+】\s*\d+\s*→\s*\r?\n.*?\r?\n【怪兽效果】\s*',

                '', text, count=1, flags=re.DOTALL

            )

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

    if card.atk is None and card.card_type == CardType.MONSTER:

        _detect_stat_resolution_path(card, monster_effects, pendulum_effects)

    return monster_effects


def _detect_stat_resolution_path(card: Card, monster_effects: List[Effect], pendulum_effects: List[Effect]):

    """P53-ARCH-7: 扫描所有效果，检测可确定ATK/DEF的原子

    填充Card.stat_resolution_path

    """

    from model.card import StatResolution, SummonOrigin

    import re

    all_effects = monster_effects + pendulum_effects

    for eff in all_effects:

        for atom in eff.atoms:

            # ATK_BECOME: "攻击力变成N" → 提取目标值

            atk_become = re.search(r'攻击力变[成为]?(\d+)', eff.effect_text)

            def_become = re.search(r'守备力变[成为]?(\d+)', eff.effect_text)

            # ATK_SET: "攻击力为N" 模式

            if not atk_become:

                atk_become = re.search(r'攻击力[为是](\d+)', eff.effect_text)

            if not def_become:

                def_become = re.search(r'守备力[为是](\d+)', eff.effect_text)

            if atk_become or def_become:

                resolved_atk = int(atk_become.group(1)) if atk_become else None

                resolved_def = int(def_become.group(1)) if def_become else None

                # 条件文本提取

                condition = ""

                if re.search(r'这个方法特殊召唤的', eff.effect_text):

                    condition = "这个方法特殊召唤的"

                elif eff.summon_origin_requirement not in (SummonOrigin.ANY, None):

                    condition = f"{eff.summon_origin_requirement.name}"

                # resolution_probability估算

                # P(SUMMON_RULE条件可满足) × P(出场后在场上存活)

                P_res = 0.4  # 默认0.3~0.5

                if eff.trigger_condition.name == "SUMMON_RULE":

                    P_res = 0.35  # 有SUMMON_RULE → 条件更苛刻

                elif '特殊召唤' in eff.effect_text:

                    P_res = 0.45  # 通过自身效果特召 → 相对可控

                # 检测是否为身板替代型（同时设置ATK和DEF）

                is_replacement = (atk_become is not None and def_become is not None)

                card.stat_resolution_path = StatResolution(

                    resolved_atk=resolved_atk,

                    resolved_def=resolved_def,

                    resolution_effect_id=eff.id,

                    resolution_condition=condition,

                    resolution_probability=P_res,

                    is_stat_replacement=is_replacement,

                )

                return  # 找到第一个即可


def _segment_effect_text(card: Card, text: str, src: ActivationSource = ActivationSource.MONSTER_TEXT) -> List[Effect]:

    """通用效果文本分段管线——怪兽效果和灵摆效果共用"""

    if not text:

        return []

    text = _normalize_newlines(text)

    if card.monster_type == MonsterType.NORMAL and src == ActivationSource.MONSTER_TEXT:

        return []

    # P??-FIX: Pendulum Normal Monsters with flavor text (marked by 【怪兽描述】)
    # treat them like Normal Monsters — return 0 monster effects.
    if (card.monster_type == MonsterType.PENDULUM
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
    text = re.sub(r'\u300c[^\u300d]+\u300d[^。，\n]*?\u964d\u4e34[^。，\n]*[\u3002\uff0c]?', '', text).strip()
    # 仪式魔法通用前导句（无「」字段引用）——"暗属性仪式怪兽的降临必需。" 等
    text = re.sub(r'[^。\n]*仪式怪兽[^。\n]*?降临必需[。，]?', '', text).strip()

    text = _filter_psct_notes(text)

    effects = _segment_text(card, text)

    # P61-FIX: 当融合/同调/超量/链接/仪式怪兽仅含素材行时（剥离后文本为空），
    # 生成合成SUMMON_RULE效果以通过解析校验。素材行在_strip_preamble中被完整剥离，
    # 导致segment_effects返回0个Effect，触发ANOMALY_NO_EFFECTS_PARSED。
    # Extended: 提取atoms避免ANOMALY_EMPTY_ATOMS；对仅含素材行的无效果怪兽
    # 添加默认召唤类型原子（FUSION_SUMMON/SYNCHRO_SUMMON/XYZ_SUMMON/LINK_SUMMON等）。
    if card.card_type == CardType.MONSTER and card.monster_type in (
        MonsterType.FUSION, MonsterType.SYNCHRO, MonsterType.XYZ, MonsterType.LINK, MonsterType.RITUAL
    ) and (not effects or all(len(e.atoms) == 0 for e in effects)):
        original = card.effect_text.strip()
        if original:
            eff = Effect(
                id=1,
                effect_text=original,
                trigger_condition=T.SUMMON_RULE,
                spell_speed=0,
            )
            eff.atoms = extract_atoms(original, card)
            if not eff.atoms:
                _su_atom_map = {
                    MonsterType.FUSION: ("FUSION_SUMMON", 1.8),
                    MonsterType.SYNCHRO: ("SYNCHRO_SUMMON", 1.8),
                    MonsterType.XYZ: ("XYZ_SUMMON", 2.0),
                    MonsterType.LINK: ("LINK_SUMMON", 1.8),
                    MonsterType.RITUAL: ("SS_RITUAL_FROM_HAND", 1.8),
                }
                atype, bval = _su_atom_map.get(card.monster_type, ("FUSION_SUMMON", 1.8))
                eff.atoms.append(AtomEffect(type=atype, base_value=bval, quantity=1))
            effects = [eff]

    # P??-FIX: Handle Ritual Spell cards whose effect text (after preamble stripping)
    # contains only the tribute requirement (“必须把场上·手卡合计3星以上的卡作为祭品”) with no SS keyword.
    # The ritual preamble 「XX」降临必要 is stripped earlier, leaving text that
    # doesn’t match any atom pattern, resulting in ANOMALY_EMPTY_ATOMS.
    if card.card_type == CardType.SPELL and card.spell_type == SpellType.RITUAL and (not effects or all(len(e.atoms) == 0 for e in effects)):
        original = card.effect_text.strip()
        if original:
            eff = Effect(
                id=1,
                effect_text=original,
                trigger_condition=T.IGNITION,
                spell_speed=1,
            )
            eff.atoms = extract_atoms(original, card)
            if not eff.atoms:
                eff.atoms.append(AtomEffect(type='SS_RITUAL_FROM_HAND', base_value=1.8, quantity=1))
            effects = [eff]

    # General fallback: cards whose entire text was consumed as preamble/condition
    # (e.g., Spell/Trap cards with only placement conditions like
    # "这张卡不用「通灵盘」的效果不能在场上出现")
    if not effects and card.effect_text.strip() and not text.strip():
        original = card.effect_text.strip()
        # For non-monster cards (Spell/Trap), PASSIVE is more appropriate
        # than SUMMON_RULE. SUMMON_RULE effects are skipped in ICP calculation
        # (calculate_icp skips SUMMON_RULE), so using it for non-monsters
        # results in ICP=0 for placement-only cards like Spirit Messages.
        is_non_monster = card.card_type in (CardType.SPELL, CardType.TRAP)
        eff = Effect(
            id=1,
            effect_text=original,
            trigger_condition=T.PASSIVE if is_non_monster else T.SUMMON_RULE,
            spell_speed=0,
        )
        eff.atoms = extract_atoms(original, card)
        if not eff.atoms:
            eff.atoms.append(AtomEffect(type='SS_SELF_FROM_HAND', base_value=0.3, quantity=1))
        effects = [eff]

    _apply_selective_hard_opt(effects, selective_hard_opts)

    # Fix A: 补卡级 USE_RESTRICTION 声明(§2.4.1.5 行1412)
    effects = _extract_cardlevel_use_restriction(card, effects)

    return effects


def _extract_cardlevel_use_restriction(card: Card, effects: List[Effect]) -> List[Effect]:
    """§2.4.1.5(框架行1412): 卡级'这张卡不能作为[X]素材'独立声明的补救提取。

    这类声明是卡级规则(独立句,常位于编号效果前),在 _strip_preamble /
    _filter_psct_notes 的剥离/过滤中可能被连带移除(如机关重联"这张卡不能
    作为连接素材"被频率句剥离贪婪吞掉)。若 effects 里尚无 USE_RESTRICTION,
    从原文扫描并以主语约束(只认"这张卡/此卡/本卡")补一个独立 effect。
    """
    if any(e.trigger_condition == T.USE_RESTRICTION for e in effects):
        return effects
    original = (card.effect_text or '').strip()
    if not original:
        return effects
    # §2.4.1.5(行1412/1414-1418): 主语须是"这张卡/此卡/本卡",中间允许
    # "在X召唤的回合"/"不用...召唤"/"不能解放，也"等修饰,关键词"素材"
    # 前允许"召唤的"。覆盖卡级声明变体(机块/尘妖/寝青蛙/疾行机人等系列)。
    pattern = re.compile(
        r'(?:这张卡|此卡|本卡)(?:[^。①②③④⑤⑥⑦⑧⑨⑩\n]{0,40})?'
        r'不能(?:作为|当作)(?:[^。①②③④⑤⑥⑦⑧⑨⑩\n]{0,20}?)'
        r'(?:同调|融合|超量|链接|连接|XYZ|仪式)[^。①②③④⑤⑥⑦⑧⑨⑩\n]*素材')
    for m in pattern.finditer(original):
        seg = m.group(0)
        # 排除"这张卡...的怪兽...不能作为"主语转折(限制的是特召出的别的怪兽)
        if re.search(r'(?:这张卡|此卡|本卡)[^。\n]*?的怪兽[^。\n]*?不能(?:作为|当作)', seg):
            continue
        next_id = max([e.id for e in effects], default=0) + 1
        effects.append(Effect(
            id=next_id,
            effect_text=seg + '。',
            trigger_condition=T.USE_RESTRICTION,
            spell_speed=0,
        ))
        return effects
    return effects
