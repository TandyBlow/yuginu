"""Python V2 执行器的 live 适配：显式白名单，不为缺状态填默认值。"""
from script_model.consume.helpers import HelperEntry
from script_model.consume.tables import TableValue
from script_model.consume.values import (Builtin, CardRef, EffectInstance,
                                         FunctionValue, PendingValue, SymbolicConst)
from .emitexpr import expr, literal


class Unavailable(Exception):
    pass


class Adapter:
    READS = {"card_method:GetOriginalType", "card_method:GetLink",
             "card_method:EnableReviveLimit", "card_method:SetSPSummonOnce",
             "engine_call:Duel.AddCustomActivityCounter", "card_method:IsStatus",
             "engine_call:Duel.GetLP"}

    def __init__(self, session):
        self.session, self.resolved, self.failures = session, [], []

    def lua(self, value, seen=None):
        seen = set() if seen is None else seen
        if isinstance(value, PendingValue):
            raise Unavailable("argument is pending")
        if isinstance(value, CardRef):
            ref = getattr(value, "native_id", None)
            if ref is None:
                if value.card_id != self.session.cid:
                    raise Unavailable("card instance has no native identity")
                ref = self.session.card["ref"]
            return f"SM.refs[{ref}]"
        if isinstance(value, EffectInstance):
            if not hasattr(value, "native_id"):
                raise Unavailable("effect has no native identity")
            return f"SM.refs[{value.native_id}]"
        if isinstance(value, SymbolicConst):
            return value.name
        if isinstance(value, Builtin):
            return value.name
        if isinstance(value, HelperEntry):
            if not value.definition:
                raise Unavailable("helper definition missing")
            return value.key
        if isinstance(value, FunctionValue):
            if value.name != "<funclit>":
                name = value.name
                if name.startswith("s."):
                    name = f"c{self.session.cid}." + name[2:]
                return name
            if id(value) in seen:
                raise Unavailable("cyclic closure")
            seen = seen | {id(value)}
            bindings, env = {}, value.capture
            while hasattr(env, "vars") and env.parent is not None:
                for key, v in env.vars.items():
                    if key != "..." and key not in bindings:
                        bindings[key] = v
                env = env.parent
            statements = [f"local {k}={self.lua(v, seen)}" for k, v in bindings.items()]
            fn = expr({"node": "FuncLit", "params": value.params, "body": value.body})
            return "(function() " + ";".join(statements) + ";return " + fn + " end)()"
        if isinstance(value, TableValue):
            arr = value.array
            if any(v is None for v in arr):
                # 序列中位 nil：逐位下标，不给后续元素左移
                parts = [f"[{i}]={self.lua(v, seen)}"
                         for i, v in enumerate(arr, 1) if v is not None]
            else:
                parts = [self.lua(v, seen) for v in arr]
            for k, v in value.hash_.items():
                if v is None or (type(k) is int and 1 <= k <= len(arr)):
                    continue  # 序列部范围内的键以序列部为准
                parts.append(f"[{self.lua(k, seen)}]={self.lua(v, seen)}")
            return "{" + ",".join(parts) + "}"
        return literal(value)

    def invoke(self, name, args, receiver=None):
        values = ",".join(self.lua(v) for v in args)
        callee = f"{self.lua(receiver)}:{name}" if receiver is not None else name
        return self.session.eval(f"return {callee}({values})")

    def resolve(self, note, args, receiver, site):
        if note not in self.READS:
            return False, None
        name = note.split(":", 1)[1]
        try:
            result = self.invoke(name, args, receiver)
        except Unavailable as exc:
            self.failures.append({"note": note, "reason": str(exc), "site": site.to_json()})
            return False, None
        self.resolved.append({"note": note, "site": site.to_json(), "result": result})
        return True, result[0] if result else None

    def helper(self, entry, args, site):
        """DEFERRED helper 整调用原生执行；成功返回结果值列表供绑定回填，
        失败返回 None 走留账路径。"""
        try:
            result = self.invoke(entry.key, args)
        except Unavailable as exc:
            self.failures.append({"note": f"helper:{entry.name}",
                                  "reason": str(exc), "site": site.to_json()})
            return None
        self.resolved.append({"note": f"helper:{entry.name}",
                              "site": site.to_json(), "result": result})
        return result

    def create(self, inst, site=None):
        name, args = ("Effect.GlobalEffect", []) if inst.origin == "global_effect" else ("Effect.CreateEffect", [inst.card])
        try:
            result = self.invoke(name, args)
        except Unavailable as exc:
            inst.native_pending = True
            self.failures.append({"note": name, "effect": inst.id,
                                  "reason": str(exc),
                                  "site": site.to_json() if site else None})
            return False
        inst.native_id = result[0]["ref"]
        return True

    def clone(self, source, inst, site=None):
        try:
            inst.native_id = self.invoke("Clone", [], source)[0]["ref"]
        except Unavailable as exc:
            inst.native_pending = True
            self.failures.append({"note": "Clone", "effect": inst.id,
                                  "reason": str(exc),
                                  "site": site.to_json() if site else None})
            return False
        if getattr(source, "native_pending", False):
            inst.native_pending = True
        return True

    def effect(self, inst, method, args, site=None):
        try:
            self.invoke(method, args, inst)
            return True
        except Unavailable as exc:
            inst.native_pending = True
            self.failures.append({"note": method, "effect": inst.id,
                                  "reason": str(exc),
                                  "site": site.to_json() if site else None})
            return False

    def try_register(self, inst, args, receiver, site):
        """注册落地：失败即标 native_pending 并留诊断，不静默提交。"""
        name = "RegisterEffect" if receiver is not None else "Duel.RegisterEffect"
        try:
            self.invoke(name, args, receiver)
            return True
        except Unavailable as exc:
            inst.native_pending = True
            self.failures.append({"note": name, "effect": inst.id,
                                  "reason": str(exc), "site": site.to_json()})
            return False
