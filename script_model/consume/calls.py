# -*- coding: utf-8 -*-
"""consume.calls — 调用分派（Interp 的调用半区）：
方法调用（效果/卡/表/引擎）、函数与 helper 调用、克隆分派。

- Invoke 按接收者类型分派：效果实例→Set*/Get*/Clone；卡→RegisterEffect；
  脚本表→本卡函数；引擎命名空间→待求值（逐次独立，R3）；
- Call 按被调者分派：Effect 工厂（创建/全局/克隆）、GetID 适配、helper 注册表、
  函数值；无法分派一律 PendingValue，不伪造目标；
- helper 调用经注册表：未支持显式留待实现诊断（L14），支持则进 lib 函数体。
"""
from . import enginefx
from .evalexpr import Env, eval_expr, expand_values
from .helpers import HelperEntry
from .values import (Builtin, CardRef, EffectInstance, FunctionValue,
                     PendingValue, ScriptTable)


class ReturnEx(Exception):
    """return 语句的多值返回信号（直线装配的提前终止）。"""

    def __init__(self, values):
        self.values = values


class CallMixin:

    def eval_call(self, x, env, site, multi=False):
        vals = self._eval_call(x, env, site)
        return vals if multi else (vals[0] if vals else None)

    def _eval_call(self, x, env, site):
        span = x.get("span")
        csite = self.site(span if span is not None else site.span)
        if x["node"] == "Invoke":
            obj = eval_expr(x["obj"], env, self, csite)
            args = expand_values(x.get("args") or [], env, self, csite)
            return self._invoke(obj, x, args, csite)
        callee = eval_expr(x["callee"], env, self, csite)
        args = expand_values(x.get("args") or [], env, self, csite)
        return self._call_value(callee, x, args, csite)

    def _invoke(self, obj, x, args, site):
        if x["method"] == "RegisterEffect" and not isinstance(obj, CardRef):
            # 非卡接收者（tc 待求值等）：目标表达式随调用节点保留（D3）
            self.unresolved_register(x, site, reason="opaque_receiver")
            return []
        if isinstance(obj, EffectInstance):
            v = enginefx.effect_method(self, obj, x, x["method"], args, site)
            return [v] if v is not None else []
        if isinstance(obj, CardRef):
            v = enginefx.card_method(self, obj, x, x["method"], args, site)
            return [v] if v is not None else []
        if isinstance(obj, ScriptTable):
            fn = obj.fn(x["method"])
            if fn is not None:
                return self._call(self.function_value(fn, obj.path,
                                  f"{obj.name}.{x['method']}"), args, site)
        if isinstance(obj, Builtin):
            return [PendingValue(x, site, f"engine_call:{obj.name}.{x['method']}")]
        return [PendingValue(x, site, "invoke_opaque")]

    def _call_value(self, callee, x, args, site):
        if isinstance(callee, Builtin):
            if callee.name == "Duel.RegisterEffect":
                return enginefx.duel_register(self, x, args, site)
            got = enginefx.factory(self, callee, x, args, site)
            if got is None:
                return [PendingValue(x, site, f"engine_call:{callee.name}")]
            return got if isinstance(got, list) else [got]
        if isinstance(callee, HelperEntry):
            return self._helper(callee, args, site)
        if isinstance(callee, FunctionValue):
            return self._call(callee, args, site)
        return [PendingValue(x, site, "call_opaque")]

    def function_value(self, fndef, path, key, capture=None):
        return FunctionValue(key, fndef.get("params") or [], fndef["body"],
                             capture=capture if capture is not None
                             else self.globals, path=path, fn_key=key)

    def _call(self, fv, args, site):
        if self.budget <= 0:
            self.halted = self.halted or "budget_exceeded"
            return []
        self.budget -= 1
        env = Env(parent=fv.capture)
        env.vars["..."] = list(args[len(fv.params):])
        saved_f, saved_p = self.fn_key, self.cur_path
        if fv.fn_key:
            self.fn_key = fv.fn_key
        if fv.path:
            self.cur_path = fv.path
        try:
            for i, p in enumerate(fv.params):
                env.declare(p, args[i] if i < len(args) else None)
            self._block(fv.body, env)
            return []
        except ReturnEx as r:
            return r.values
        finally:
            self.fn_key, self.cur_path = saved_f, saved_p

    def _helper(self, entry, args, site):
        if not entry.supported:
            self.emit("helper_pending", site, helper=entry.name,
                      definition_line=entry.definition_line)
            return [PendingValue({"node": "Name", "id": f"aux.{entry.name}"},
                                 site, "helper_not_implemented")]
        fv = self.function_value(entry.definition, entry.path, entry.key,
                                 capture=self.registry.lib_globals())
        return self._call(fv, args, site)

    def clone_effect(self, src, x, site):
        if isinstance(src, EffectInstance):
            inst = EffectInstance(site, "clone", card=src.card, parent=src)
            self.emit("clone", site, effect=inst.id, parent=src.id)
            self.instances.append(inst)
            return inst
        self.emit("clone_unresolved", site, note="clone_source_unresolved")
        return PendingValue(x, site, "clone_source_unresolved")
