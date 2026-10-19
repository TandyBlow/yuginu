# -*- coding: utf-8 -*-
"""creator — 效果创建识别与注册条目：`local eN=<创建调用>` 的两类来源——
引擎 Effect.CreateEffect/GlobalEffect 与公共库 helper 注册表。注册表语义=
"本次调用返回效果"：只收 return 首表达式求值为引擎效果的 aux.* 尾名（AST
分析：引擎构造调用/经返回效果的调用链/返回本函数内创建效果的局部变量，跨
函数 fixpoint；2026-10-19 扫描 procedure/utility 得 22 名）。返回闭包/
普通值/无返回的 helper（UnionEquipOperation、NecroValleyFilter、
EnablePendulumAttribute 等）不收——闭包内的效果创建发生在后续调用链。
RegEntry 构造与未解析注册的合成记录也在此。新依赖确认后扩充。
"""
from script_model.format.base import Unexplained
from script_model.format.effect import EffectRecord, RegEntry
from script_model.lua.parse import dotted_name

from .expr import _cls, cv_expr

_LIB_CREATORS = frozenset({
    "AddContactFusionProcedure", "AddDrytronSpSummonEffect",
    "AddEquipSpellEffect", "AddFusionEffectProc",
    "AddFusionEffectProcUltimate", "AddLinkProcedure", "AddRitualProcEqual",
    "AddRitualProcEqual2", "AddRitualProcEqual2Code",
    "AddRitualProcEqual2Code2", "AddRitualProcEqualCode",
    "AddRitualProcGreater", "AddRitualProcGreater2",
    "AddRitualProcGreater2Code", "AddRitualProcGreater2Code2",
    "AddRitualProcGreaterCode", "AddRitualProcUltimate",
    "AddThisCardInGraveAlreadyCheck", "AddUrsarcticSpSummonEffect",
    "BecomeOriginalCode", "EnableChangeCode", "EnableNeosReturn"})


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
    lib=注册表内 aux.*；其余（闭包工厂/普通值/未知）→ None。"""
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


def _register(rec, s, recv):
    rec.register.append(_register_entry(s, recv))


def _register_entry(s, recv=None):
    """注册语句 → RegEntry（via 按接收者；Duel Call 形态 target=第二参数）。"""
    via = {"c": "c:RegisterEffect", "Duel": "Duel.RegisterEffect",
           "tc": "tc:RegisterEffect"}.get(recv, "other")
    src = s.source if _cls(s) == "Invoke" else (
        s.args[1] if recv == "Duel" and len(s.args) > 1 else None)
    return RegEntry(via=via, span=s.line,
                    target=cv_expr(src) if src else None)


def _unresolved_register(st, s, recv=None):
    """注册实参静态不可解析（动态/被遮蔽/函数外效果）→ 合成 reg@<行> 记录，
    附 unresolved_register UNEXPLAINED 并计入 unexplained_ids（partial），
    注册行为不静默丢失、也不误挂到已知效果；接收者仍按语法保留 via/目标。"""
    name, n = f"reg@{s.line}", 1
    while name in st["used"]:
        n += 1
        name = f"reg@{s.line}#{n}"
    st["used"].add(name)
    rec = EffectRecord(node_id=name, span=s.line, attrs=[], handlers={},
                       register=[_register_entry(s, recv)], op_info=[],
                       labels=[])
    rec.unexplained = Unexplained(
        code="unresolved_register", detail="注册实参静态不可解析，效果本体未建模")
    st["unexp"].append(name)
    st["effects"].append(rec)
