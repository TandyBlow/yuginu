# -*- coding: utf-8 -*-
"""consume.enginefx — 引擎适配层：效果实例方法、克隆/创建工厂、注册分派。

- Set* 逐调用入动作史（不合并）；Get* 读有效槽位（确定，无引擎状态）；
- Clone：源表达式在克隆时点解析为实例，取当时有效状态快照（契约 §3），
  `e:Clone()` 与 `Effect.Clone(e)` 同一规则；
- RegisterEffect：接收者为卡且实参是效果实例 → 注册事件；实参不是
  已解析效果 → 保留 via/目标表达式/实参/位置的未解析注册（D2/D3），
  不挂到最近创建的效果，不静默丢弃；
- 其余引擎调用（Duel.*/Card.* 状态）逐次产生待求值，不缓存复用（R3）。
"""
from .values import (Builtin, CardRef, EffectInstance, FunctionValue,
                     GroupRef, PendingValue, ScriptTable, Site)
from .serialize import plain as _ref


def effect_method(rt, inst, x, method, args, site):
    if method == "Clone":
        return rt.clone_effect(inst, x, site)
    if method.startswith("Set"):
        if rt.adapter and not rt.adapter.effect(inst, method, args, site):
            rt.emit("native_action_pending", site, effect=inst.id, method=method)
        inst.apply(method, args, x.get("span") or site.span)
        rt.emit("set_action", site, effect=inst.id, set=method,
                args=[_ref(a) for a in args])
        return None
    if method.startswith("Get"):
        v = inst.effective(f"Set{method[3:]}")
        if v is not None:
            return v
        return rt.pending(x, site, f"effect_method:{method}", args, inst)
    return PendingValue(x, site, f"effect_method:{method}", True)


def _register_native(rt, eff, args, receiver, site):
    """两种注册形态同一拦截：native_pending 或落地失败都不得提交原生，
    留 native_register_pending 诊断（清单内允许项由验收闸门按位置核对）。"""
    if rt.adapter:
        if getattr(eff, "native_pending", False) or \
                not rt.adapter.try_register(eff, args, receiver, site):
            rt.emit("native_register_pending", site, effect=eff.id)


def card_method(rt, card, x, method, args, site):
    if method == "RegisterEffect":
        eff = args[0] if args else None
        if isinstance(eff, EffectInstance):
            _register_native(rt, eff, list(args), card, site)
            via = _via_of(x)
            eff.registrations.append({"via": via, "span": site.span,
                                      "target": _ref(card)})
            rt.emit("register", site, effect=eff.id, via=via,
                    target=_ref(card))
            return None
        return rt.unresolved_register(x, site, reason="arg_not_effect")
    return rt.pending(x, site, f"card_method:{method}", args, card)


def duel_call(rt, x, args, site):
    """Duel.* 与其余引擎调用：待求值，逐次独立（R3 不复用）。"""
    name = _callee_text(x)
    return PendingValue(x, site, f"engine_call:{name}")


def factory(rt, callee, x, args, site):
    """Effect.CreateEffect / Effect.GlobalEffect / Effect.Clone / GetID。"""
    name = callee.name
    if name == "Effect.CreateEffect":
        inst = EffectInstance(site, "create", card=args[0] if args else None)
        return rt.register_instance(inst, site)
    if name == "Effect.GlobalEffect":
        return rt.register_instance(EffectInstance(site, "global_effect"),
                                    site)
    if name == "Effect.Clone":
        return rt.clone_effect(args[0] if args else None, x, site)
    if name == "GetID":
        d = rt.registry._script_opt("script/utility.lua")
        fn = (d or {}).get("functions", {}).get("GetID")
        if fn:
            from .evalexpr import Env
            env = Env(parent=rt.registry.lib_globals())
            env.declare("self_code", rt.card_id)
            env.declare("self_table", rt.self_table)
            fv = rt.function_value(fn, "script/utility.lua", "GetID", capture=env)
            return rt._call(fv, [], site)
        return [rt.self_table, rt.card_id]
    return None


def duel_register(rt, x, args, site):
    """Duel.RegisterEffect 与卡侧同一拦截（缺口加固：不再直呼原生注册）；
    已解析效果→注册事件（via=Duel.RegisterEffect）；不透明实参→未解析
    注册，保留实参与位置（D3），不静默丢弃。"""
    eff = args[0] if args else None
    if isinstance(eff, EffectInstance):
        target = args[1] if len(args) > 1 else None
        _register_native(rt, eff, list(args), None, site)
        eff.registrations.append({"via": "Duel.RegisterEffect",
                                  "span": site.span,
                                  "target": _ref(target)})
        rt.emit("register", site, effect=eff.id, via="Duel.RegisterEffect",
                target=_ref(target))
        return []
    rt.unresolved_register(x, site, reason="opaque_register")
    return []


def _via_of(x):
    if x["node"] == "Invoke":
        obj = x["obj"]
        text = obj.get("id") if obj["node"] == "Name" else _src(obj)
        return f"{text}:RegisterEffect"
    return "Duel.RegisterEffect"


def _src(e):
    if e["node"] == "Name":
        return e["id"]
    if e["node"] == "Field":
        return f"{_src(e['obj'])}.{e['name']}"
    if e["node"] == "Lit":
        return repr(e["value"])
    return f"<{e['node']}>"


def _callee_text(x):
    if x["node"] == "Call":
        return _src(x["callee"])
    return f"{_src(x['obj'])}:{x['method']}"
