# -*- coding: utf-8 -*-
"""completeness_rules — 完整性审计冻结规则表与义务守恒（§五.1 冻结口径）。

数据表与 rules_sets/rules_obligations（review_outputs/completeness-taxonomy
v3 送审件）逐字一致；compute_obligations 为唯一义务入口（含
effect_record/lua_to_v2_fidelity）。禁名称前缀判定：一切方法集显式枚举。
"""
WIRED = {"SpecialSummon", "SendtoHand", "Destroy", "SendtoGrave", "Remove",
         "SendtoDeck", "SpecialSummonStep", "SpecialSummonComplete",
         "Damage", "Draw", "Recover"}
DUEL_ACTION = {
    "Equip", "EquipComplete", "Overlay", "RemoveOverlayCard", "MoveToField",
    "ReturnToField", "MoveSequence", "SwapSequence", "ChangePosition",
    "DiscardHand", "DiscardDeck", "ShuffleHand", "ShuffleDeck", "ShuffleExtra",
    "ShuffleSetCard", "SortDecktop", "RevealSelectDeckSequence", "PayLPCost",
    "SetLP", "Release", "ReleaseRitualMaterial", "SSet", "MSet", "Summon",
    "SynchroSummon", "XyzSummon", "LinkSummon", "CreateToken",
    "NegateActivation", "NegateEffect", "NegateRelatedChain", "NegateSummon",
    "NegateAttack", "BreakEffect", "RaiseEvent", "RaiseSingleEvent",
    "ChainAttack", "SwapControl", "GetControl", "SwapDeckAndGrave",
    "ChangeBattleDamage", "AdjustInstantly", "Readjust", "AdjustAll", "Win",
    "SkipPhase", "ChangeAttacker", "ChangeAttackTarget", "ChangeTargetCard",
    "ChangeTargetPlayer", "ChangeTargetParam", "TossDice", "TossCoin",
    "RockPaperScissors", "RemoveCounter", "SendtoExtraP",
    "ChangeChainOperation", "MajesticCopy",
}
DUEL_PLAYER_INPUT = {
    "SelectMatchingCard", "SelectTarget", "SelectYesNo", "SelectEffectYesNo",
    "SelectOption", "SelectPosition", "SelectField", "SelectDisableField",
    "SelectTribute", "SelectReleaseGroup", "SelectReleaseGroupEx",
    "SelectFusionMaterial", "SelectTunerMaterial", "SelectSynchroMaterial",
    "SelectXyzMaterial", "AnnounceNumber", "AnnounceAttribute", "AnnounceCard",
    "AnnounceRace", "AnnounceLevel", "AnnounceType", "AnnounceCoin",
    "ConfirmCards", "ConfirmDecktop", "ConfirmExtratop", "GrabSelectedCard",
}
DUEL_HINT = {"Hint", "HintSelection"}
DUEL_CHAIN_METADATA = {
    "SetOperationInfo", "ClearOperationInfo", "GetOperationInfo",
    "GetOperationCount", "SetTargetPlayer", "SetTargetParam", "SetTargetCard",
    "SetSelectedCard", "ClearTargetCard", "SetChainLimit",
    "SetChainLimitTillChainEnd", "GetTargetCount", "GetReadyChain",
    "GetCurrentChain", "GetTargetsRelateToChain", "SetFusionMaterial",
    "SetSynchroMaterial", "AddCustomActivityCounter",
}
DUEL_QUERY = {
    "IsExistingMatchingCard", "GetLocationCount", "IsExistingTarget",
    "GetMatchingGroup", "GetFirstTarget", "GetFieldGroupCount",
    "GetTurnPlayer", "GetAttacker", "IsPlayerAffectedByEffect",
    "GetCurrentPhase", "GetAttackTarget", "GetMZoneCount",
    "GetMatchingGroupCount", "IsPlayerCanDraw", "GetLocationCountFromEx",
    "GetLP", "CheckReleaseGroup", "GetTurnCount", "GetChainMaterial",
    "IsChainNegatable", "CheckLPCost", "CheckLocation", "GetFusionMaterial",
    "GetOperatedGroup", "GetDecktopGroup", "IsChainDisablable",
    "GetCustomActivityCount", "GetActivityCount", "GetReleaseGroup",
    "GetFieldCard", "GetFirstMatchingCard", "IsAbleToEnterBP",
    "IsCanRemoveCounter", "IsPlayerCanSpecialSummonCount",
    "GetRitualMaterial", "CheckTribute", "IsMainPhase", "GetRitualMaterialEx",
    "IsEnvironment", "GetFieldGroup", "IsChainSolving", "GetBattleMonster",
    "GetBattleDamage", "GetSZoneCount", "GetUsableMZoneCount", "GetCounter",
    "CheckChainTarget", "GetLinkedZone", "GetOverlayCount", "IsChainDisabled",
    "GetLinkedGroup", "CheckChainUniqueness", "GetSynchroMaterial",
    "GetMustMaterial", "GetOverlayGroup", "IsPlayerCanRelease",
    "IsSummonCancelable", "GetDrawCount", "IsPlayerCanSendtoGrave",
    "GetBattledCount", "CheckXyzMaterial", "IsPlayerCanSendtoDeck",
    "GetExtraTopGroup", "CheckTunerMaterial", "CheckSynchroMaterial",
    "IsBattlePhase", "IsTurnPlayer", "IsPlayerCanAdditionalSummon",
    "IsDamageCalculated", "IsPlayerCanRemove", "IsPlayerCanSummon",
    "IsPlayerCanDiscardDeckAsCost", "IsPlayerCanSSet", "CheckEvent",
    "IsPlayerCanDiscardDeck", "IsPlayerCanSpecialSummonMonster",
    "CheckPhaseActivity", "IsCanAddCounter", "CheckRemoveOverlayCard",
    "CheckReleaseGroupEx", "IsPlayerCanSpecialSummon", "GetLastSelectHint",
    "CheckMustMaterial",
}
DUEL_NEEDS_REVIEW = {"RDComplete", "CalculateDamage"}
DUEL_FLAG_SYSTEM = {"GetFlagEffect", "SetFlagEffectLabel", "GetFlagEffectLabel",
                    "ResetFlagEffect", "RegisterFlagEffect", "EnableGlobalFlag",
                    "DisableShuffleCheck", "DisableSelfDestroyCheck",
                    "SetDiceResult", "GetDiceResult", "SetCoinResult",
                    "GetCoinResult"}
SET_ROLE = {
    "SetType": "effect_kind", "SetCode": "effect_code_contextual",
    "SetOperation": "handler_operation", "SetTarget": "handler_target",
    "SetCondition": "handler_condition", "SetCost": "handler_cost",
    "SetValue": "handler_value", "SetProperty": "effect_property",
    "SetCategory": "effect_category", "SetReset": "effect_duration",
    "SetCountLimit": "effect_count_limit", "SetRange": "effect_range",
    "SetDescription": "effect_text", "SetTargetRange": "effect_range",
    "SetHintTiming": "effect_timing", "SetOwnerPlayer": "effect_owner",
    "SetAbsoluteRange": "effect_range",
}
CARD_SIDE_SET = {"SetLabel", "SetLabelObject", "SetStatus", "SetCounterLimit",
                 "SetUniqueOnField", "SetFlagEffectLabel", "SetHint",
                 "SetCardTarget", "SetTurnCounter", "SetSPSummonOnce",
                 "SetMaterial"}
SET_DECL = set(SET_ROLE)
LIFECYCLE = {"RegisterEffect", "RegisterFlagEffect", "CreateEffect",
             "GlobalEffect", "ResetFlagEffect", "ResetEffect"}
EFFECT_CLONE = {"Clone", "CopyEffect", "ReplaceEffect"}
CARD_MUTATION = {
    "AddCounter", "AddCard", "AddMonsterAttribute", "AssumeProperty",
    "Remove", "RemoveCard", "CancelCardTarget", "CancelToGrave",
    "RemoveOverlayCard", "ReverseInDeck", "KeepAlive", "Merge", "Sub",
    "Clear", "UseCountLimit", "EnableCounterPermit", "EnableDualState",
}
CARD_SELECT = {
    "RandomSelect", "Select", "SelectSubGroup", "SelectSubGroupEach",
    "SelectUnselect", "SelectableSelect", "SelectWithSumEqual",
    "SelectWithSumGreater", "FilterSelect",
}
GROUP_QUERY = {
    "GetCount", "GetClassCount", "GetMaxGroup", "GetMinGroup", "GetFirst",
    "GetNext", "GetSum", "IsExists", "Filter", "FilterCount", "CheckSubGroup",
    "CheckSubGroupEach", "IsContains", "GetValue",
}
GROUP_MUTATION = {"AddCard", "DeleteGroup", "Clear", "Merge", "Sub",
                  "KeepAlive"}
OBLIGATIONS = {
    "wired_action": ["O-ACTION", "O-REPR-STRUCT"],
    "action_candidate": ["O-ACTION", "O-REPR-STRUCT"],
    "interaction_query": ["O-DEP", "O-REPR-STRUCT"],
    "interaction_select": ["O-DEP", "O-REPR-STRUCT"],
    "interaction_hint": ["O-REPR-STRUCT"],
    "chain_metadata": ["O-DEP", "O-REPR-STRUCT"],
    "flag_metadata": ["O-REPR-STRUCT", "O-DEP"],
    "declaration_surface": ["O-DECL-ATTR", "O-REPR-STRUCT"],
    "card_mutation": ["O-ACTION", "O-REPR-STRUCT"],
    "group_operation": ["O-DEP", "O-REPR-STRUCT"],
    "registration": ["O-REG", "O-REPR-STRUCT"],
    "helper_call": ["O-DEP", "O-IDENT", "O-REPR-STRUCT"],
    "name_call": ["O-DEP", "O-IDENT", "O-REPR-STRUCT"],
    "local_helper": ["O-DEP", "O-IDENT", "O-REPR-STRUCT"],
    "text_only": ["O-REPR-STRUCT"],
    "chained_call": ["O-DEP", "O-IDENT", "O-REPR-STRUCT"],
    "identity_unproven": ["O-IDENT", "O-DEP", "O-REPR-STRUCT"],
    "dynamic_call": ["O-DEP", "O-IDENT", "O-REPR-STRUCT"],
    "unresolved_receiver": ["O-IDENT", "O-DEP", "O-REPR-STRUCT"],
    "needs_review": ["O-REPR-STRUCT", "O-UNCLASSIFIED-GAP"],
    "noncall_structure": ["O-REPR-STRUCT"],
    "effect_record": ["O-REG"],
    "lua_to_v2_fidelity": ["O-FIDELITY"],
}
ROLE_OBLIGATION = {
    "effect_code_contextual": "O-TRIGGER",
    "handler_condition": "O-CONDITION",
    "handler_cost": "O-COST",
    "handler_target": "O-TARGET",
    "handler_operation": "O-OPERATION",
    "handler_value": "O-OPERATION",
    "effect_count_limit": "O-LIMIT",
    "effect_duration": "O-DURATION",
}
DECL_ROLES = ("effect_", "handler_")


def compute_obligations(primary_class, roles, identity_status, candidates):
    """守恒计算：类集合∪角色义务∪身份规则∪声明候选；去重保序。"""
    outs = list(OBLIGATIONS[primary_class])
    for role in roles:
        if role in ROLE_OBLIGATION:
            outs.append(ROLE_OBLIGATION[role])
        if primary_class == "declaration_surface" \
                or "declaration_surface" in (candidates or []) \
                or role.startswith(DECL_ROLES):
            outs.append("O-DECL-ATTR")
    if identity_status == "unproven":
        outs.extend(["O-IDENT", "O-DEP"])
    if primary_class == "needs_review":
        outs.append("O-UNCLASSIFIED-GAP")
    deduped = []
    for item in outs:
        if item not in deduped:
            deduped.append(item)
    return deduped
