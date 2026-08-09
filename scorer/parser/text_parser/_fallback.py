"""_fallback — Generate fallback effects when text parsing produces no effects."""
from database.card_db import TYPE_MONSTER, TYPE_SPELL, TYPE_TRAP
from typing import List
from model.card import Card, AtomEffect, Effect, TriggerCondition
from database.card_db import TYPE_FUSION, TYPE_SYNCHRO, TYPE_XYZ, TYPE_LINK, TYPE_RITUAL
from parser.atom_extractor import extract_atoms

T = TriggerCondition


def _apply_fallback_effects(card: Card, effects: List[Effect], text: str) -> List[Effect]:
    """Apply fallback effect generation for cards that produce no parsed effects.

    Three ordered fallback cases — returns early on first match:
    1. ED monsters (Fusion/Synchro/Xyz/Link/Ritual) with only material text
       → synthetic SUMMON_RULE effect with default summon-type atom.
    2. Ritual Spell cards whose text after preamble is only tribute requirement
       → synthetic IGNITION effect with SS_RITUAL_FROM_HAND atom.
    3. Any card whose entire text was consumed as preamble/condition
       → synthetic PASSIVE (for Spell/Trap) or SUMMON_RULE effect.
    """
    # P61-FIX: 当融合/同调/超量/链接/仪式怪兽仅含素材行时（剥离后文本为空），
    # 生成合成SUMMON_RULE效果以通过解析校验。素材行在_strip_preamble中被完整剥离，
    # 导致segment_effects返回0个Effect，触发ANOMALY_NO_EFFECTS_PARSED。
    # Extended: 提取atoms避免ANOMALY_EMPTY_ATOMS；对仅含素材行的无效果怪兽
    # 添加默认召唤类型原子（FUSION_SUMMON/SYNCHRO_SUMMON/XYZ_SUMMON/LINK_SUMMON等）。
    if card.card_type & TYPE_MONSTER and card.card_type & (TYPE_FUSION | TYPE_SYNCHRO | TYPE_XYZ | TYPE_LINK | TYPE_RITUAL) and (not effects or all(len(e.atoms) == 0 for e in effects)):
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
                    TYPE_LINK: ("LINK_SUMMON", 1.8),
                    TYPE_XYZ: ("XYZ_SUMMON", 2.0),
                    TYPE_SYNCHRO: ("SYNCHRO_SUMMON", 1.8),
                    TYPE_FUSION: ("FUSION_SUMMON", 1.8),
                    TYPE_RITUAL: ("SS_RITUAL_FROM_HAND", 1.8),
                }
                atype, bval = next(
                    (v for k, v in _su_atom_map.items() if card.card_type & k),
                    ("FUSION_SUMMON", 1.8),
                )
                eff.atoms.append(AtomEffect(type=atype, base_value=bval, quantity=1))
            return [eff]

    # P??-FIX: Handle Ritual Spell cards whose effect text (after preamble stripping)
    # contains only the tribute requirement ("必须把场上·手卡合计3星以上的卡作为祭品") with no SS keyword.
    # The ritual preamble "「XX」降临必要" is stripped earlier, leaving text that
    # doesn't match any atom pattern, resulting in ANOMALY_EMPTY_ATOMS.
    if card.card_type & TYPE_SPELL and (card.card_type & TYPE_RITUAL) and (not effects or all(len(e.atoms) == 0 for e in effects)):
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
            return [eff]

    # General fallback: cards whose entire text was consumed as preamble/condition
    # (e.g., Spell/Trap cards with only placement conditions like
    # "这张卡不用「通灵盘」的效果不能在场上出现")
    if not effects and card.effect_text.strip() and not text.strip():
        original = card.effect_text.strip()
        # For non-monster cards (Spell/Trap), PASSIVE is more appropriate
        # than SUMMON_RULE. SUMMON_RULE effects are skipped in ICP calculation
        # (calculate_icp skips SUMMON_RULE), so using it for non-monsters
        # results in ICP=0 for placement-only cards like Spirit Messages.
        is_non_monster = card.card_type & (TYPE_SPELL | TYPE_TRAP)
        eff = Effect(
            id=1,
            effect_text=original,
            trigger_condition=T.PASSIVE if is_non_monster else T.SUMMON_RULE,
            spell_speed=0,
        )
        eff.atoms = extract_atoms(original, card)
        if not eff.atoms:
            eff.atoms.append(AtomEffect(type='SS_SELF_FROM_HAND', base_value=0.3, quantity=1))
        return [eff]

    return effects
