"""Independent S2 source-classification engine (verifier mirror). 零生产导入。
与 wire/targets.py 同规则独立书写：规则表/语义驻留/事件记账/fresh 内联/
链求值（unknown 沿包装传播、组合一致才继承）。供重放器驱动。"""
from verify_targets_mirror import (CORES, DERIVE_METHODS,
                                   ENGINE_VALUE_APIS, RECEIVER_ENGINE_METHODS,
                                   SELECT_REGIONS, UNKNOWN_, gate_check)



class Sources:
    def __init__(self, script, fname, params, entries, loops, closures,
                 id2ptr):
        self.script, self.fname, self.params, self.entries = \
            script, fname, params, entries
        self.loops, self.closures, self.id2ptr = loops, closures, id2ptr
        self.records, self.fresh_mode, self.fresh_registry = {}, False, None

    def rec(self, key, **fields):
        # fresh 模式（使用点内联链）走独立注册表：与生产 use() 同构，
        # 同形描述符已入共享表也不复用——见证只含本次使用的指针
        reg = self.fresh_registry if self.fresh_mode else self.records
        d = reg.get(key)
        if d is None:
            d = dict(fields)
            if self.fresh_mode:
                d["fresh"] = True
            reg[key] = d
        return d

    def unknown(self, reason):
        return self.rec(("unknown", reason), kind="unknown", reason=reason,
                        events={}, ptrs=[])

    def _evl(self, d, name):
        if d.get("fresh"):
            return list(d.get("ptrs") or [])
        return [p for _s, p in d.get("events", {}).get(name, [])]

    def _event(self, d, name, scope, ptr):
        # name=None（接收者位中间链）也记账，与生产一致
        lst = d.setdefault("events", {}).setdefault(name, [])
        lst[:] = [e for e in lst if e[0] != scope]
        lst.append((scope, ptr))

    def _keep(self, d, name, scope, ptr):
        if d.get("fresh"):
            if ptr:
                d["ptrs"].append(ptr)
        else:
            self._event(d, name, scope, ptr)

    def classify(self, node, bindings, name=None, scope=None):
        if node is None:
            return None
        p = self.id2ptr.get(id(node))
        tag = node.get("node")
        if tag == "Name":
            return self._name(node, bindings, p)
        if tag == "Invoke":
            return self._invoke(node, bindings, name, scope, p)
        if tag == "Call":
            return self._call(node, bindings, name, scope, p)
        return self.unknown("dynamic_expression")

    def _name(self, node, bindings, p):
        nid = node.get("id")
        gated = gate_check(self.loops, self.closures, p, nid)
        if gated:
            return self.unknown(gated)
        d = bindings.get(nid)
        if d is UNKNOWN_:
            return self.unknown("unresolved_binding")
        if d is None:
            if nid in self.params and self.entries.get(self.fname):
                idx = self.params.index(nid)
                return self.rec(("handler_param", self.fname, idx),
                                kind="handler_param", function=self.fname,
                                param_index=idx, events={}, ptrs=[])
            return self.unknown("non_handler_param" if nid in self.params
                                else "unresolved_name")
        return d

    def _invoke(self, node, bindings, name, scope, p):
        method, obj = node.get("method"), node.get("obj")
        nid = obj.get("id") if isinstance(obj, dict) else None
        base = self.classify(obj, bindings)
        sub = self._eval(base, nid) if base is not None             else {"origin": "unknown"}
        provable = sub["origin"] in CORES
        if method in RECEIVER_ENGINE_METHODS and not provable:
            return self.unknown("receiver_unprovable")
        if method in DERIVE_METHODS and not provable:
            return self.unknown("receiver_unprovable")
        if method in RECEIVER_ENGINE_METHODS:
            d = self.rec(("engine_value", method, id(base)),
                         kind="engine_value", api=method, events={}, ptrs=[],
                         receiver=base, receiver_name=nid)
        elif method in DERIVE_METHODS:
            d = self.rec(("derived", id(base), method), kind="derived",
                         base=base, op=method, events={}, ptrs=[],
                         base_name=nid)
        elif method == "GetLabelObject":
            return self.unknown("getlabelobject_opaque")
        else:
            return self.unknown("undeclared_method")
        self._keep(d, name, scope, p)
        return d
    def _call(self, node, bindings, name, scope, p):
        callee = node.get("callee") or {}
        if callee.get("node") != "Field":
            return self.unknown("dynamic_expression")
        obj, api = (callee.get("obj") or {}).get("id"), callee.get("name")
        if obj == "Duel":
            if "Duel" in self.params or bindings.get("Duel") is not None:
                return self.unknown("shadowed_namespace")
            if api in SELECT_REGIONS:
                args = node.get("args") or []
                locs = sorted({str(a["name"])[9:] for i in SELECT_REGIONS[api]
                               if i < len(args)
                               and isinstance(a := args[i], dict)
                               and str(a.get("name", ""))
                               .startswith("LOCATION_")})
                d = self.rec(("select", tuple(locs)), kind="select",
                             locations=locs, events={}, ptrs=[])
                self._keep(d, name, scope, p)
                return d
            if api in ENGINE_VALUE_APIS:
                d = self.rec(("engine_value", api, None), kind="engine_value",
                             api=api, events={}, ptrs=[])
                self._keep(d, name, scope, p)
                return d
            return self.unknown("undeclared_api")
        if obj == "Effect" and api == "GetLabelObject":
            return self.unknown("getlabelobject_opaque")
        if obj == "Group" and api == "FromCards":
            args = node.get("args") or []
            inputs = [self.classify(a, bindings) for a in args]
            d = self.rec(("composite", tuple(id(x) for x in inputs)),
                         kind="composite", base=inputs, op="FromCards",
                         events={}, ptrs=[],
                         input_names=[a.get("id") if isinstance(a, dict)
                                      else None for a in args])
            self._keep(d, name, scope, p)
            return d
        return self.unknown("dynamic_expression")

    def _eval(self, d, name):
        if d is None:
            return {"origin": "unknown", "reason": "unresolved_binding",
                    "locations": [], "witnesses": [], "derivations": []}
        kind = d.get("kind")
        if kind == "alias":
            sub = self._eval(d["base"], d.get("src_name"))
            if sub["origin"] != "unknown":
                sub["derivations"] = sub["derivations"] + [
                    {"op": "alias", "name": d.get("src_name"),
                     "ptrs": self._evl(d, name)}]
            return sub
        if kind == "derived":
            sub = self._eval(d["base"], d.get("base_name"))
            if sub["origin"] == "unknown":
                return sub
            sub["derivations"] = sub["derivations"] + [
                {"op": d["op"], "ptrs": self._evl(d, name)}]
            return sub
        if kind == "composite":
            subs = [self._eval(x, nm) for x, nm in
                    zip(d["base"], d.get("input_names") or [])]
            step = {"op": "Group.FromCards", "ptrs": self._evl(d, name),
                    "inputs": [{"origin": s["origin"], "reason": s["reason"],
                                "locations": s["locations"]} for s in subs]}
            heads = {(s["origin"], tuple(s["locations"])) for s in subs}
            if len(heads) == 1 and subs[0]["origin"] == "select":
                return {"origin": "select", "reason": None,
                        "locations": list(subs[0]["locations"]),
                        "witnesses": sorted({w for s in subs
                                             for w in s["witnesses"]}),
                        "derivations": [step]}
            return {"origin": "unknown", "reason": "mixed_composition",
                    "locations": [], "witnesses": [], "derivations": [step]}
        if kind == "select":
            return {"origin": "select", "reason": None,
                    "locations": list(d["locations"]),
                    "witnesses": self._evl(d, name), "derivations": []}
        if kind == "handler_param":
            return {"origin": "handler_param", "reason": None, "locations": [],
                    "witnesses": [], "derivations": [],
                    "param_index": d["param_index"], "function": d["function"]}
        if kind == "engine_value":
            out = {"origin": "engine_value", "reason": None, "locations": [],
                   "witnesses": self._evl(d, name), "derivations": [],
                   "engine_api": d["api"]}
            if d.get("receiver") is not None:
                sub = self._eval(d["receiver"], d.get("receiver_name"))
                out["receiver"] = {"origin": sub["origin"],
                                   "reason": sub["reason"]}
            return out
        return {"origin": "unknown", "reason": d.get("reason"),
                "locations": [], "witnesses": [], "derivations": []}
