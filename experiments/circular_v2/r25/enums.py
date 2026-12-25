"""Shared R25 enums: capability kinds, states, evidence and limits."""

CAPABILITY_KINDS = (
    "removal", "grave_banish", "erase", "negate", "discard", "lock",
    "protection", "recovery", "direct_win", "burn", "resource", "unknown",
)
IMPEDANCE_KINDS = ("removal", "grave_banish", "erase", "negate")
REMOVAL_SUBTYPES = (
    "destroy", "banish", "send_grave", "to_hand", "to_deck",
    "control_change", "other_leave",
)
NEGATE_MODES = ("activate", "effect", "summon", "other")
NEGATE_SCOPES = (
    "monster", "spell", "trap", "spell_trap", "omni", "summon", "unknown",
)
SOFT_HARD = ("soft", "hard", "unknown")
STATES = (
    "realized", "activatable_now", "conditional_on_event", "needs_setup",
    "opponent_dependent", "random_dependent", "abstract", "engine_confirmed",
    "unknown", "refuted",
)
EVIDENCE_LEVELS = (
    "V0_static_text", "V0_raw_lua", "V0_v2_ast", "V1_index",
    "V2_engine_offer", "V3_engine_resolve", "V4_engine_zone",
    "V5_engine_reuse", "manual",
)
LOCK_SCOPES = (
    "special_summon", "monster_effect", "spell_effect", "trap_effect",
    "grave_effect", "search", "deck_summon", "banish", "gy_send",
    "attribute", "race", "level", "zone", "summon_count", "other",
)
PROTECTION_SCOPES = (
    "target", "battle_target", "indestructible_battle",
    "indestructible_effect", "immune_activated", "immune_type", "immune_all",
    "leave_replacement", "destroy_replacement", "cannot_negate", "other",
)
DAMAGE_SOURCES = ("effect", "battle", "cost", "other")
WIN_STATUS = ("WIN_SELF", "WIN_OPP", "DRAW", "ONGOING", "UNKNOWN")
