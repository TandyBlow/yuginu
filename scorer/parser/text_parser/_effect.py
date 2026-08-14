"""_effect — thin orchestrator: delegates to 6 sub-modules"""
from typing import Optional
from model.card import Card, EffectMeta
from ._effect_init import _apply_effect_init
from ._effect_props import _apply_effect_props
from ._effect_atoms import _extract_effect_atoms
from ._effect_meta import _process_effect_meta
from ._effect_seq import _disambiguate_sequential
from ._effect_enhance import _apply_effect_enhancements

# Re-export for callers that import from this module
__all__ = ['_parse_single_effect']

def _parse_single_effect(card: Card, text: str, eid: int) -> Optional[EffectMeta]:
    """解析单个效果文本为Effect对象（委派到子模块）。"""

    # Phase 1: Init — rule detection, EffectMeta creation, trigger_condition
    eff, is_final = _apply_effect_init(card, text, eid)
    if is_final:
        return eff

    # Phase 2: Props — spell_speed, timing, frequency, summon conditions, trigger_constraint
    _apply_effect_props(eff, card, text, eid)

    # Phase 3: Atoms — self_lock, atom extraction, targets_how, cost extraction
    _extract_effect_atoms(eff, card, text, eid)

    # Phase 4: Meta — trigger_subject, activation_source, PASSIVE_META_GRANT, legacy fallback
    _process_effect_meta(eff, card, text, eid)

    # Phase 5: Sequential — 再 disambiguation, PASSIVE implicit, ConditionalEnhancement, 那之后, implicit seq
    _disambiguate_sequential(eff, card, text, eid)

    # Phase 6: Enhancements — OptionalAlternativeActivationCost, ConditionalChoiceUpgrade,
    #   PASSIVE zone, triggered_passive, ON_OTHER_CARD_ACTIVATE, ON_TARGETED, final guard
    eff = _apply_effect_enhancements(eff, card, text, eid)

    return eff
