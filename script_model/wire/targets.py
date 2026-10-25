# -*- coding: utf-8 -*-
"""wire.targets — S2 目标来源：族槽声明×规则表×来源描述符（origin/派生分离）。

契约（六点收紧）：按族声明目标槽（不共用 arg0 假设）；origin ∈
select/handler_param/engine_value/unknown，派生（别名/组操作/组合）单独
成链；区域只从声明实参位读取（池内实测位）；Group.FromCards 按输入组合，
不当作区域选卡；GetHandler 须证明接收者，GetLabelObject 两形态统一降级；
handler_param 仅限有入口（direct/锚定注册）的回调函数形参——helper 归属
不赋予引擎 ABI。绑定基座=walk.visit（与 SEARCH linkage 同源时序，遍历
驱动见 targets_run.scan_function）。描述符按语义键驻留：同键跨分支合并
保 id 相同、见证/指针累积——区域同源不声称唯一起点，区域异源跨分支合并
=UNKNOWN 留账 unresolved_binding。
"""
from .summon_structure import nodes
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
                  "SelectWithSumEqual", "GetMaxGroup", "GetOverlayGroup"}
# Invoke 引擎值方法：接收者可证才成 engine_value（GetHandler 同族）
RECEIVER_ENGINE_METHODS = {"GetHandler", "GetBattleTarget",
                           "GetFirstCardTarget", "GetEquipTarget"}
CORE_KINDS = ("select", "handler_param", "engine_value")
WRAPPER_KINDS = ("alias", "derived", "composite")


class Engine:
    """单卡目标来源引擎：描述符驻留 + 目标实参分类（live bindings）。"""

    def __init__(self, script, entries):
        self.script, self.entries = script, entries
        self.params = {fn: list(fd.get("params") or [])
                       for fn, fd in (script.get("functions") or {}).items()}
        self.descs, self.targets = {}, {}
        self.id2ptr = {id(n): p for p, n in nodes(script, "")}

    def desc(self, key, **fields):
        d = self.descs.get(key)
        if d is None:
            d = dict(fields)
            self.descs[key] = d
        return d

    def ptr(self, node):
        return self.id2ptr.get(id(node))

    def _unknown(self, reason):
        return self.desc(("unknown", reason), kind="unknown", reason=reason)

    def _select(self, call, ptr):
        api = call["callee"].get("name")
        args = call.get("args") or []
        locs = set()
        for i in SELECT_REGIONS.get(api, ()):
            if i < len(args) and isinstance(args[i], dict) \
                    and str(args[i].get("name", "")).startswith("LOCATION_"):
                locs.add(str(args[i]["name"])[9:])
        locs = sorted(locs)
        d = self.desc(("select", tuple(locs)), kind="select", api=api,
                      locations=locs, witnesses=[])
        if ptr and ptr not in d["witnesses"]:
            d["witnesses"].append(ptr)
        return d

    def classify(self, node, bindings, fname):
        if node is None:
            return None
        tag = node.get("node")
        if tag == "Name":
            return self._name(node.get("id"), bindings, fname)
        if tag == "Invoke":
            return self._invoke(node, bindings, fname)
        if tag == "Call":
            return self._call(node, bindings, fname)
        return self._unknown("dynamic_expression")

    def _name(self, nid, bindings, fname):
        d = bindings.get(nid)
        if d is UNKNOWN:  # 已绑定但不可证（循环体写入降级/分支合并 UNKNOWN）
            return self._unknown("unresolved_binding")
        if d is None:  # 绑定外名字：回调形参（有入口）或不可解析
            if nid in self.params.get(fname, []) and self.entries.get(fname):
                idx = self.params[fname].index(nid)
                return self.desc(("handler_param", fname, idx),
                                 kind="handler_param", function=fname,
                                 param_index=idx)
            reason = "non_handler_param" if nid in self.params.get(fname, []) \
                else "unresolved_name"
            return self._unknown(reason)
        return d

    def _invoke(self, node, bindings, fname):
        method, ptr = node.get("method"), self.ptr(node)
        base = self.classify(node.get("obj"), bindings, fname)
        provable = base is not None and base.get("kind") != "unknown"
        if method in RECEIVER_ENGINE_METHODS:
            if not provable:
                return self._unknown("receiver_unprovable")
            d = self.desc(("engine_value", method, id(base)),
                          kind="engine_value", api=method, ptrs=[],
                          receiver=base)
            if ptr and ptr not in d["ptrs"]:
                d["ptrs"].append(ptr)
            return d
        if method in DERIVE_METHODS:
            if not provable:
                return self._unknown("receiver_unprovable")
            return self.desc(("derived", id(base), method), kind="derived",
                             base=base, op=method, ptrs=[])
        if method == "GetLabelObject":
            return self._unknown("getlabelobject_opaque")
        return self._unknown("undeclared_method")

    def _call(self, node, bindings, fname):
        callee = node.get("callee") or {}
        ptr = self.ptr(node)
        if callee.get("node") != "Field":
            return self._unknown("dynamic_expression")
        obj, api = (callee.get("obj") or {}).get("id"), callee.get("name")
        if obj == "Duel":
            if api in SELECT_REGIONS:
                return self._select(node, ptr)
            if api in ENGINE_VALUE_APIS:
                d = self.desc(("engine_value", api, None),
                              kind="engine_value", api=api, ptrs=[])
                if ptr and ptr not in d["ptrs"]:
                    d["ptrs"].append(ptr)
                return d
            return self._unknown("undeclared_api")
        if obj == "Effect" and api == "GetLabelObject":
            return self._unknown("getlabelobject_opaque")
        if obj == "Group" and api == "FromCards":
            inputs = [self.classify(a, bindings, fname)
                      for a in node.get("args") or []]
            if any(d is None or d.get("kind") == "unknown" for d in inputs):
                return self._unknown("mixed_composition")
            return self.desc(("composite", tuple(id(d) for d in inputs)),
                             kind="composite", base=inputs, op="FromCards",
                             ptrs=[ptr] if ptr else [])
        return self._unknown("dynamic_expression")

    def unwrap(self, d):
        """描述符链 → (origin, reason, source_locations, derivations, core)。
        derivations 按来源→使用点排序（外层包装先入、反转后为应用序）。"""
        steps, core = [], d
        while core is not None and core.get("kind") in WRAPPER_KINDS:
            if core["kind"] == "composite":
                cores = [self.unwrap(x)[4] for x in core["base"]]
                heads = {(c.get("kind"), tuple(c.get("locations") or []))
                         for c in cores}
                if len(heads) == 1 and cores[0].get("kind") in CORE_KINDS:
                    steps.append({"op": "Group.FromCards",
                                  "ptrs": list(core.get("ptrs") or [])})
                    core = cores[0]
                    continue
                return "unknown", "mixed_composition", [], \
                    list(reversed(steps)), None
            steps.append({"op": core["op"],
                          **({"name": core["name"]} if "name" in core else {}),
                          "ptrs": list(core.get("ptrs") or [])})
            core = core["base"]
        if core is not None and core.get("kind") in CORE_KINDS:
            return core["kind"], None, core.get("locations") or [], \
                list(reversed(steps)), core
        reason = core.get("reason") if core is not None else "unresolved_binding"
        return "unknown", reason, [], list(reversed(steps)), core
