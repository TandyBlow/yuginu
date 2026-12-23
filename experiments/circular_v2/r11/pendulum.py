"""Installer for R11 pendulum state/rules overlay."""
from .pendulum_orig import ORIG
from .pendulum_state import (clone, codes_in, free_sseq, init_state,
                             select_candidates, state_key, take, _loc_names)
from .pendulum_rules import (can_use_effect, events_after,
                             state_goal_holds_r11, state_goal_missing_r11,
                             trigger_ready)
from .pendulum_state import PEND_TYPE, is_pendulum, level_of, scale_of


def install():
    import experiments.circular_v2.r8.state as st8
    import experiments.circular_v2.r8.state_util as su
    import experiments.circular_v2.r8.effect_support as es
    import experiments.circular_v2.r8.planner as pl8
    from .semantics_r11 import rebind
    if not ORIG:
        ORIG["init_state"] = st8.init_state
        ORIG["clone"] = st8.clone
        ORIG["state_key"] = st8.state_key
        ORIG["take"] = st8.take
        ORIG["codes_in"] = su.codes_in
        ORIG["events_after"] = su.events_after
        ORIG["goal_missing"] = pl8.state_goal_missing
        ORIG["normalize_goal"] = pl8.normalize_goal
    for old, new in ((st8.init_state, init_state), (st8.clone, clone),
                     (st8.state_key, state_key), (st8.take, take),
                     (st8.free_sseq, free_sseq),
                     (st8.select_candidates, select_candidates),
                     (su.select_candidates, select_candidates),
                     (su.codes_in, codes_in), (su.events_after, events_after),
                     (su._locs, _loc_names),
                     (es.can_use_effect, can_use_effect),
                     (pl8.state_goal_missing, state_goal_missing_r11)):
        rebind(old, new)
    st8.free_sseq = free_sseq
    st8.select_candidates = select_candidates
    st8.events_after = events_after
    su.select_candidates = select_candidates
    su.codes_in = codes_in
    su.events_after = events_after
    es.can_use_effect = can_use_effect
    pl8.state_goal_missing = state_goal_missing_r11
    pl8.state_goal_holds = state_goal_holds_r11
