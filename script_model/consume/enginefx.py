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


def effect_method(rt, inst, x, method, args, site):
    if method == "Clone":
        return rt.clone_effect(inst, x, site)
    if method.startswith("Set"):
        inst.apply(method, args, x.get("span") or site.span)
        rt.emit("set_action", site, effect=inst.id, set=method,
                args=[_ref(a) for a in args])
        return None
    if method.startswith("Get"):
        v = inst.effective(f"Set{method[3:]}")
        return v[-1] if isinstance(v, list) and v else v
    return PendingValue(x, site, f"effect_method:{method}", True)


def card_method(rt, card, x, method, args, site):
    if method == "RegisterEffect":
        eff = args[0] if args else None
        if isinstance(eff, EffectInstance):
            via = _via_of(x)
            eff.registrations.append({"via": via, "span": site.span,
                                      "target": _ref(card)})
            rt.emit("register", site, effect=eff.id, via=via,
                    target=_ref(card))
            return None
        return rt.unresolved_register(x, site, reason="arg_not_effect")
    return PendingValue(x, site, f"card_method:{method}")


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
        return [rt.self_table, rt.card_id]
    return None


def duel_register(rt, x, args, site):
    """Duel.RegisterEffect：已解析效果→注册事件（via=Duel.RegisterEffect）；
    不透明实参→未解析注册，保留实参与位置（D3），不静默丢弃。"""
    eff = args[0] if args else None
    if isinstance(eff, EffectInstance):
        eff.registrations.append({"via": "Duel.RegisterEffect",
                                  "span": site.span,
                                  "target": _ref(args[1] if len(args) > 1
                                                 else None)})
        rt.emit("register", site, effect=eff.id, via="Duel.RegisterEffect",
                target=_ref(args[1] if len(args) > 1 else None))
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


def _ref(v):
    if isinstance(v, EffectInstance):
        return {"$effect": v.id}
    if isinstance(v, CardRef):
        return {"$card": v.card_id}
    if isinstance(v, GroupRef):
        return {"$group": v.gid}
    if isinstance(v, FunctionValue):
        return {"$fn": v.name}
    if isinstance(v, Builtin):
        return {"$builtin": v.name}
    if isinstance(v, PendingValue):
        return {"$pending": v.site.span}
    return v
