# -*- coding: utf-8 -*-
"""creator — 效果创建识别：`local eN=<创建调用>` 的两类来源——引擎
Effect.CreateEffect（含点路径限定形态与 GlobalEffect）与公共库 helper
注册表。注册表只收"确认会创建引擎效果"的 aux.* 尾名：依据=script.zip
公共库（procedure/utility）中函数体直接含 Effect.CreateEffect/
GlobalEffect、及其调用链闭包（2026-10-19 扫描得 64 名）；不收
NecroValleyFilter 等返回闭包/普通值的 helper。新依赖确认后扩充。
"""
from script_model.lua.parse import dotted_name

from .expr import _cls

_LIB_CREATORS = frozenset({
    "AddBanishRedirect", "AddContactFusionProcedure",
    "AddDrytronSpSummonEffect", "AddEquipSpellEffect", "AddFusionEffectProc",
    "AddFusionEffectProcUltimate", "AddFusionProcCode2",
    "AddFusionProcCode2FunRep", "AddFusionProcCode3", "AddFusionProcCode4",
    "AddFusionProcCodeFun", "AddFusionProcCodeFunRep", "AddFusionProcCodeRep",
    "AddFusionProcCodeRep2", "AddFusionProcFun2", "AddFusionProcFunFun",
    "AddFusionProcFunFunRep", "AddFusionProcFunRep", "AddFusionProcFunRep2",
    "AddFusionProcMix", "AddFusionProcMixRep", "AddFusionProcShaddoll",
    "AddLinkProcedure", "AddRitualProcEqual", "AddRitualProcEqual2",
    "AddRitualProcEqual2Code", "AddRitualProcEqual2Code2",
    "AddRitualProcEqualCode", "AddRitualProcGreater", "AddRitualProcGreater2",
    "AddRitualProcGreater2Code", "AddRitualProcGreater2Code2",
    "AddRitualProcGreaterCode", "AddRitualProcUltimate",
    "AddSynchroMixProcedure", "AddSynchroProcedure", "AddSynchroProcedure2",
    "AddThisCardInGraveAlreadyCheck", "AddUrsarcticSpSummonEffect",
    "AddXyzProcedure", "AddXyzProcedureLevelFree", "BecomeOriginalCode",
    "BeginPuzzle", "CreateMaterialReasonCardRelation", "DrytronSpSummonCost",
    "EnableArcanaCoin", "EnableBESRemove", "EnableChangeCode",
    "EnableDualAttribute", "EnableExtraDeckSummonCountLimit",
    "EnableNeosReturn", "EnablePendulumAttribute",
    "EnableReviveLimitPendulumSummonable", "EnableSpiritReturn",
    "EnableUnionAttribute", "GiveUpNormalDraw", "RegisterMergedDelayedEvent",
    "RegisterMergedDelayedEvent_ToSingleCard",
    "RegisterMergedDelayedEvent_ToSingleCard_AddOperation", "SetUnionState",
    "SpiritReturnReg", "ThisCardInGraveAlreadyCheckReg",
    "UnionEquipOperation", "UrsarcticSpSummonOperation"})


def is_creator(s):
    """`local eN=<创建调用>` → 变量名；其余语句 → None。"""
    if _cls(s) != "LocalAssign" or len(s.values) != 1 or not s.targets:
        return None
    v = s.values[0]
    if _cls(v) not in ("Call", "Invoke"):
        return None
    return str(s.targets[0].id) if _kind(_callee_name(v)) else None


def _kind(path):
    """创建调用分类：engine=引擎效果构造（…CreateEffect/GlobalEffect）；
    lib=注册表内 aux.* helper；其余（含返回闭包/普通值的 aux.*）→ None。"""
    if not path:
        return None
    tail = path.rsplit(".", 1)[-1]
    if tail in ("CreateEffect", "GlobalEffect"):
        return "engine"
    if path.startswith("aux.") and tail in _LIB_CREATORS:
        return "lib"
    return None


def _callee_name(call):
    """被调名完整点路径（Effect.CreateEffect / aux.AddRitualProcGreater2…）。"""
    return dotted_name(getattr(call, "func", None)) or ""
