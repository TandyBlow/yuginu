"""Runtime patches over R23 simulator (facade)."""
from experiments.circular_v2.r23 import actions as AC
from experiments.circular_v2.r23 import demands as DM
from experiments.circular_v2.r23 import effect_parse as EP
from experiments.circular_v2.r23 import state as ST
from experiments.circular_v2.r23 import supplies as SUP
from experiments.circular_v2.r23 import triggers as TRG

from . import patch_state as PS
from .patch_actions import _apply, _apply_normal, _apply_tribute, \
    _enumerate, _fusion_allowed, _tribute_actions
from .patch_locks import (_filter_locks, _is_special_action, _lock_allows,
                          _normal_slots, _opp_active, _static_extra,
                          _text_conditions_ok)
from .patch_sem import _normalize_semantics, _semantics
from .patch_state import (_NORM_CACHE, _ORIG, _VIRTUAL_SEMANTICS,
                          clear_virtual_semantics,
                          register_virtual_semantics)
from .patch_supply import (_apply_one_wrap, _can_pay, _cand_score,
                           _clone_state, _collect_triggers, _hand_playable,
                           _parse_tokens)


def install():
    if PS._INSTALLED:
        return
    PS._ORIG["clone"] = ST.State.clone
    ST.State.clone = _clone_state
    PS._ORIG["semantics"] = EP.card_semantics
    PS._ORIG["enumerate_actions"] = AC.enumerate_actions
    PS._ORIG["apply_action"] = AC.apply_action
    PS._ORIG["collect"] = TRG.collect
    PS._ORIG["cand_score"] = SUP._cand_score
    PS._ORIG["can_pay"] = DM._can_pay
    PS._ORIG["apply_one"] = SUP._apply_one
    EP.card_semantics = _semantics
    AC.enumerate_actions = _enumerate
    AC.apply_action = _apply
    TRG.collect = _collect_triggers
    SUP._cand_score = _cand_score
    SUP._apply_one = _apply_one_wrap
    DM._can_pay = _can_pay
    ST.parse_tokens = _parse_tokens
    PS._INSTALLED = True
