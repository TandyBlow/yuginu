# -*- coding: utf-8 -*-
"""wire.targets — S2 目标来源：族槽声明×规则表×来源描述符（origin/派生分离）。

契约（六点收紧+首轮复核 R1/R2）：按族声明目标槽；origin ∈ select/
handler_param/engine_value/unknown，派生单独成链；区域只从声明实参位读；
Group.FromCards 按输入组合（一致 select 才继承，混合降 unknown）；GetHandler
等带接收者引擎方法须证明接收者；GetLabelObject 两形态统一降级；GetOverlay
Group 返回宿主叠放素材（非接收者子集）→ 引擎值非组派生；handler_param 仅
限有入口（direct/锚定注册）的回调形参。绑定基座=walk.visit。
证据生命周期（R2）：Engine 每函数一份（跨函数零污染）；事件按 (描述符,
绑定名) 记账、同作用域覆盖/跨作用域累积（分支合并保多见证、顺序重绑不
残留）；内联链走 fresh 注册表（每次使用自带指针）；证据在使用点经 _eval
沿链按消耗名快照——未来事件、他名事件、他函数事件均不入账。
"""
from .summon_structure import nodes
from .targets_eval import EvalMixin
from .targets_gates import Gates
from .walk import UNKNOWN

FAMILY_TARGET_SLOTS = {"DESTROY": 0, "SEND_TO_GY": 0, "BANISH": 0,
                       "SEND_TO_HAND": 0, "SEND_TO_DECK": 0, "SEARCH": 0,
                       "SPECIAL_SUMMON": 0, "SPECIAL_SUMMON_STEP": 0}
FAMILY_APIS = {"Destroy": "DESTROY", "SendtoGrave": "SEND_TO_GY",
               "Remove": "BANISH", "SendtoHand": "SEND_TO_HAND",
               "SendtoDeck": "SEND_TO_DECK", "SpecialSummon": "SPECIAL_SUMMON",
               "SpecialSummonStep": "SPECIAL_SUMMON_STEP"}
SELECT_REGIONS = {"SelectMatchingCard": (3, 4), "SelectTarget": (3, 4),
                  "GetMatchingGroup": (2, 3), "GetFieldGroup": (1, 2)}
ENGINE_VALUE_APIS = {"GetFirstTarget", "GetAttacker", "GetAttackTarget",
                     "GetTargetsRelateToChain", "GetChainInfo",
                     "GetFusionMaterial", "GetReleaseGroup", "CreateToken",
                     "SelectFusionMaterial", "GetFirstMatchingCard",
                     "GetDecktopGroup", "GetFieldCard"}
DERIVE_METHODS = {"GetFirst", "GetNext", "Filter", "SelectSubGroup",
                  "Select", "FilterSelect", "RandomSelect",
                  "SelectWithSumEqual", "GetMaxGroup"}
RECEIVER_ENGINE_METHODS = {"GetHandler", "GetBattleTarget",
                           "GetFirstCardTarget", "GetEquipTarget",
                           "GetOverlayGroup"}
CORE_KINDS = ("select", "handler_param", "engine_value")
WRAPPER_KINDS = ("alias", "derived", "composite")


class Engine(EvalMixin):
    """单函数目标来源引擎：描述符驻留 + 事件记账 + 使用点链求值。"""

    def __init__(self, fname, params, entries, id2ptr, gates):
        self.fname, self.params, self.entries = fname, params, entries
        self.id2ptr, self.gates = id2ptr, gates
        self.descs, self.targets = {}, {}

    def desc(self, key, fresh=None, **fields):
        reg = self.descs if fresh is None else fresh
        d = reg.get(key)
        if d is None:
            d = dict(fields)
            if fresh is not None:
                d["fresh"] = True
            reg[key] = d
        return d

    def ptr(self, node):
        return self.id2ptr.get(id(node))

    def _unknown(self, reason, fresh=None):
        return self.desc(("unknown", reason), fresh=fresh, kind="unknown",
                         reason=reason)

    def _evlist(self, d, name):
        if d.get("fresh"):
            return list(d.get("ptrs") or [])
        return [p for _s, p in d.get("events", {}).get(name, [])]

    def _event(self, d, name, scope, ptr):
        # name=None（接收者位中间链）也记账：链求值按 None 键取中间指针
        ev = d.setdefault("events", {})
        lst = ev.setdefault(name, [])
        lst[:] = [e for e in lst if e[0] != scope]  # 同作用域覆盖
        lst.append((scope, ptr))

    def _select(self, call, ptr, name, scope, fresh):
        api = call["callee"].get("name")
        args = call.get("args") or []
        locs = sorted({str(a["name"])[9:] for i in
                       SELECT_REGIONS.get(api, ()) if i < len(args)
                       and isinstance(a := args[i], dict)
                       and str(a.get("name", "")).startswith("LOCATION_")})
        d = self.desc(("select", tuple(locs)), fresh=fresh, kind="select",
                      api=api, locations=locs, ptrs=[])
        if d.get("fresh"):
            if ptr:
                d["ptrs"].append(ptr)  # 内联链自带见证（与引擎值一致）
            return d
        self._event(d, name, scope, ptr)
        return d

    def classify(self, node, bindings, name=None, scope=None, fresh=None):
        if node is None:
            return None
        tag = node.get("node")
        if tag == "Name":
            return self._name(node, bindings, fresh)
        if tag == "Invoke":
            return self._invoke(node, bindings, name, scope, fresh)
        if tag == "Call":
            return self._call(node, bindings, name, scope, fresh)
        return self._unknown("dynamic_expression", fresh)

    def _name(self, node, bindings, fresh):
        nid = node.get("id")
        gated = self.gates.check(self.ptr(node), nid) \
            if self.gates is not None else None
        if gated is not None:
            return self._unknown(gated, fresh)
        d = bindings.get(nid)
        if d is UNKNOWN:
            return self._unknown("unresolved_binding", fresh)
        if d is None:
            if nid in self.params and self.entries.get(self.fname):
                idx = self.params.index(nid)
                return self.desc(("handler_param", self.fname, idx),
                                 fresh=fresh, kind="handler_param",
                                 function=self.fname, param_index=idx)
            return self._unknown("non_handler_param" if nid in self.params
                                 else "unresolved_name", fresh)
        return d

    def _invoke(self, node, bindings, name, scope, fresh):
        method, ptr = node.get("method"), self.ptr(node)
        obj = node.get("obj")
        base = self.classify(obj, bindings, fresh=fresh)
        provable = base is not None and self._eval(
            base, obj.get("id") if isinstance(obj, dict) else None
        )["origin"] in CORE_KINDS
        if method in RECEIVER_ENGINE_METHODS:
            if not provable:
                return self._unknown("receiver_unprovable", fresh)
            d = self.desc(("engine_value", method, id(base)), fresh=fresh,
                          kind="engine_value", api=method, ptrs=[],
                          receiver=base,
                          receiver_name=obj.get("id")
                          if isinstance(obj, dict) else None)
            if ptr:
                d["ptrs"].append(ptr) if d.get("fresh") else \
                    self._event(d, name, scope, ptr)
            return d
        if method in DERIVE_METHODS:
            if not provable:
                return self._unknown("receiver_unprovable", fresh)
            d = self.desc(("derived", id(base), method), fresh=fresh,
                          kind="derived", base=base, op=method,
                          base_name=obj.get("id")
                          if isinstance(obj, dict) else None, ptrs=[])
            if ptr:
                d["ptrs"].append(ptr) if d.get("fresh") else \
                    self._event(d, name, scope, ptr)
            return d
        if method == "GetLabelObject":
            return self._unknown("getlabelobject_opaque", fresh)
        return self._unknown("undeclared_method", fresh)

    def _call(self, node, bindings, name, scope, fresh):
        callee = node.get("callee") or {}
        ptr = self.ptr(node)
        if callee.get("node") != "Field":
            return self._unknown("dynamic_expression", fresh)
        obj, api = (callee.get("obj") or {}).get("id"), callee.get("name")
        if obj == "Duel":
            if "Duel" in self.params or bindings.get("Duel") is not None:
                return self._unknown("shadowed_namespace", fresh)
            if api in SELECT_REGIONS:
                return self._select(node, ptr, name, scope, fresh)
            if api in ENGINE_VALUE_APIS:
                d = self.desc(("engine_value", api, None), fresh=fresh,
                              kind="engine_value", api=api, ptrs=[])
                if ptr:
                    d["ptrs"].append(ptr) if d.get("fresh") else \
                        self._event(d, name, scope, ptr)
                return d
            return self._unknown("undeclared_api", fresh)
        if obj == "Effect" and api == "GetLabelObject":
            return self._unknown("getlabelobject_opaque", fresh)
        if obj == "Group" and api == "FromCards":
            inputs = [self.classify(a, bindings, fresh=fresh)
                      for a in node.get("args") or []]
            names = [a.get("id") if isinstance(a, dict) else None
                     for a in node.get("args") or []]
            d = self.desc(("composite", tuple(id(x) for x in inputs)),
                          fresh=fresh, kind="composite", base=inputs,
                          input_names=names, op="FromCards", ptrs=[])
            if ptr:
                d["ptrs"].append(ptr) if d.get("fresh") else \
                    self._event(d, name, scope, ptr)
            return d
        return self._unknown("dynamic_expression", fresh)
