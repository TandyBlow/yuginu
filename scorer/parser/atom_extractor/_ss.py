"""_ss — 由 atom_extractor.py 拆出，特殊召唤原子提取入口"""

import re
from model.card import (
    Card, CardType, AtomEffect, ScopeCondition, Rider, BattlePosition, TargetOwner,
)
from parser.scope_extractor import extract_scope
from parser.anaphoric_resolver import resolve_anaphoric_references, extract_antecedent_scope

from ._ss_formal import _extract_ss_formal
from ._ss_nonformal import _extract_ss_nonformal

def _extract_ss(atoms: list[AtomEffect], text: str, card: Card, condition_text: str = ""):
    """完整特殊召唤子类型区分"""
    # P88-FIX-2: Skip SS extraction when '特殊召唤' appears ONLY in trigger-condition context
    _has_active_ss = bool(re.search(r'(?:从.{0,20}(?:卡组|手卡|墓地|除外|额外卡组).{0,40}|以.{0,20}?墓地.{0,40}|自己的.{0,20}(?:手卡|墓地|除外|卡组|额外卡组).{0,40})特殊召唤', text))
    if not _has_active_ss:
        _after_activation = text.split('才能发动', 1)[1] if '才能发动' in text else ''
        _has_formal_summon = bool(re.search(
            r'融合召唤|同调召唤|超量召唤|链接召唤|连接召唤|仪式召唤', _after_activation
        ))
        if not _has_formal_summon:
            _has_ss_action_in_effect = False
            if _after_activation and '特殊召唤' in _after_activation:
                if not re.search(
                    r'特殊召唤(?:·反转(?:召唤)?)?(?:成功)?(?:的)?(?:时|時|した|する|の?场合|場合|之际|际|の?際)',
                    _after_activation
                ):
                    _has_ss_action_in_effect = True
            if not _has_ss_action_in_effect:
                if re.search(r'(?:对方|对手).{0,40}特殊召唤(?:·反转(?:召唤)?)?(?:成功)?(?:的)?(?:时|時|した|する|の?场合|場合|之际|际|の?際|发动)', text):
                    return
                if re.search(r'(?:召唤(?:·反转召唤)?·特殊召唤(?:·反转(?:召唤)?)?(?:成功)?(?:的)?(?:时|時|した|する|の?场合|場合|之际|际|の?際|发动)|特殊召唤(?:·反转(?:召唤)?)?(?:成功)?(?:的)?(?:时|時|した|する|の?场合|場合|之际|际|の?際|发动))', text):
                    return

    scopes = extract_scope(text, card)
    _extract_ss_formal(atoms, text, scopes)
    _extract_ss_nonformal(atoms, text, card, scopes, condition_text)
