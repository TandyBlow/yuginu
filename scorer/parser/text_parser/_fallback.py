"""_fallback — Generate fallback effects when text parsing produces no effects."""
from database.card_db import TYPE_MONSTER, TYPE_SPELL, TYPE_TRAP
from typing import List
from model.card import Card, AtomEffect, EffectMeta, TriggerCondition
from database.card_db import TYPE_FUSION, TYPE_SYNCHRO, TYPE_XYZ, TYPE_LINK, TYPE_RITUAL
from parser.atom_extractor import extract_atoms

T = TriggerCondition


def _apply_fallback_effects(card: Card, effects: List[EffectMeta], text: str) -> List[EffectMeta]:
    """Apply fallback effect generation for cards that produce no parsed effects.

    Three ordered fallback cases — returns early on first match:
    1. ED monsters (Fusion/Synchro/Xyz/Link/Ritual) with only material text
       → synthetic SUMMON_RULE effect with default summon-type atom.
    2. Ritual Spell cards whose text after preamble is only tribute requirement
       → synthetic IGNITION effect with SS_RITUAL_FROM_HAND atom.
    3. Any card whose entire text was consumed as preamble/condition
       → synthetic PASSIVE (for Spell/Trap) or SUMMON_RULE effect.
    """
    # 2026-08-13 删除：额外卡组怪兽仅素材行时不再合成 SUMMON_RULE 效果。
    # 素材行已由 _extract_material_requirement 提取为 MATERIAL_REQUIREMENT 声明原子
    # （parser/text_parser/_core.py:97-98）；vanilla 额外卡组怪兽无真效果，row1 留空正确。
    # 旧行为：合成 SUMMON_RULE + 默认召唤类型原子（FUSION_SUMMON=1.8 等），
    # 但该 atoms 又被 aggregator/score_card.py:32-34 擦空（死信息），对 ICP 零贡献。

    # P??-FIX: Handle Ritual Spell cards whose effect text (after preamble stripping)
    # contains only the tribute requirement ("必须把场上·手卡合计3星以上的卡作为祭品") with no SS keyword.
    # The ritual preamble "「XX」降临必要" is stripped earlier, leaving text that
    # doesn't match any atom pattern, resulting in ANOMALY_EMPTY_ATOMS.
    if card.ctype & TYPE_SPELL and (card.ctype & TYPE_RITUAL) and (not effects or all(len(e.atoms) == 0 for e in effects)):
        original = card.cdesc.strip()
        if original:
            eff = EffectMeta(
                id=1,
                effect_text=original,
                spell_speed=1,
            )
            eff._trigger_condition = T.IGNITION
            eff.atoms = extract_atoms(original, card)
            if not eff.atoms:
                eff.atoms.append(AtomEffect(type='SS_RITUAL_FROM_HAND', base_value=1.8, quantity=1))
            return [eff]

    # General fallback: cards whose entire text was consumed as preamble/condition
    # (e.g., Spell/Trap cards with only placement conditions like
    # "这张卡不用「通灵盘」的效果不能在场上出现")
    if not effects and card.cdesc.strip() and not text.strip():
        original = card.cdesc.strip()
        # 2026-08-13 迁移：怪兽文本被前导剥离完全消耗 → 无真效果，不再合成 SUMMON_RULE
        # （声明原子 CANNOT_*_SUMMON / MATERIAL_REQUIREMENT 已承载其出场/素材信息，ICP 同为零）。
        # 非怪兽（魔陷）保留 PASSIVE（放置条件作为被动持续存在计分）。
        if not (card.ctype & (TYPE_SPELL | TYPE_TRAP)):
            return []
        eff = EffectMeta(
            id=1,
            effect_text=original,
            spell_speed=0,
        )
        eff._trigger_condition = T.PASSIVE
        eff.atoms = extract_atoms(original, card)
        if not eff.atoms:
            eff.atoms.append(AtomEffect(type='SS_SELF_FROM_HAND', base_value=0.3, quantity=1))
        return [eff]

    return effects
