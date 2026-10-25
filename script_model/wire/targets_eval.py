# -*- coding: utf-8 -*-
"""wire.targets_eval — 来源链求值（绑定/使用点快照），Engine 的求值混入。

U04 冻结语义：包装描述符（alias/derived/composite）的创建事件携带创建
时点的完整证据视图（_self_view）；_eval 读该名字的事件视图并合并——
别名之后的源名重绑定不会追回改写既有别名的证明。同作用域覆盖/跨作用域
累积（分支合并并集多见证）；fresh（内联链）直接用创建视图。unknown 沿
包装传播；组合仅同区域 select 全体才继承。core 事件仍为指针载荷。
"""


class EvalMixin:

    def _event(self, d, name, scope, ptr):
        """core 事件：指针载荷（同作用域覆盖/跨作用域累积）。"""
        ev = d.setdefault("events", {})
        lst = ev.setdefault(name, [])
        lst[:] = [e for e in lst if e[0] != scope]
        lst.append((scope, ptr))

    def _record(self, d, name, scope, view):
        """包装事件：创建时点完整视图载荷（同作用域覆盖/跨作用域累积）。"""
        ev = d.setdefault("events", {})
        lst = ev.setdefault(name, [])
        lst[:] = [e for e in lst if e[0] != scope]
        lst.append((scope, view))

    def _keep(self, d, name, scope, view, ptr):
        if d.get("fresh"):
            d["snap"] = view  # 内联链：创建视图即使用点视图
        else:
            self._record(d, name, scope, view)

    def _self_view(self, d, own_ptr):
        """包装描述符在当前基础状态下的完整证据视图。"""
        kind = d["kind"]
        if kind == "alias":
            sub = self._eval(d["base"], d.get("src_name"))
            if sub["origin"] != "unknown":
                sub = dict(sub)
                sub["derivations"] = sub["derivations"] + [
                    {"op": "alias", "name": d.get("src_name"),
                     "ptrs": [own_ptr] if own_ptr else []}]
            return sub
        if kind == "derived":
            sub = self._eval(d["base"], d.get("base_name"))
            if sub["origin"] == "unknown":
                return sub  # unknown 沿包装传播
            sub = dict(sub)
            sub["derivations"] = sub["derivations"] + [
                {"op": d["op"], "ptrs": [own_ptr] if own_ptr else []}]
            return sub
        subs = [self._eval(x, nm) for x, nm in
                zip(d["base"], d.get("input_names") or [])]
        step = {"op": "Group.FromCards", "ptrs": [own_ptr] if own_ptr else [],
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

    def _combine(self, views):
        out = dict(views[0])
        out["witnesses"] = sorted({w for v in views
                                   for w in v.get("witnesses") or []})
        ds = [v.get("derivations") or [] for v in views]
        if all(len(d) == len(ds[0]) for d in ds) and all(
                all(ds[k][i]["op"] == ds[0][i]["op"]
                    for i in range(len(ds[0]))) for k in range(len(ds))):
            out["derivations"] = [
                dict(ds[0][i],
                     ptrs=sorted({p for d in ds
                                  for p in d[i].get("ptrs") or []}))
                for i in range(len(ds[0]))]
        return out

    def _eval(self, d, name):
        """链求值：包装读创建视图（U04 冻结），core 读指针事件。"""
        if d is None:
            return {"origin": "unknown", "reason": "unresolved_binding",
                    "locations": [], "witnesses": [], "derivations": []}
        kind = d.get("kind")
        if kind in ("alias", "derived", "composite"):
            if d.get("fresh"):
                views = [d["snap"]]
            else:
                views = [v for _s, v in d.get("events", {}).get(name, [])]
            if not views:
                return {"origin": "unknown", "reason": "unresolved_binding",
                        "locations": [], "witnesses": [], "derivations": []}
            return self._combine(views)
        if kind == "select":
            return {"origin": "select", "reason": None,
                    "locations": list(d["locations"]),
                    "witnesses": self._evlist(d, name), "derivations": [],
                    "core": d}
        if kind == "handler_param":
            return {"origin": "handler_param", "reason": None,
                    "locations": [], "witnesses": [], "derivations": [],
                    "param_index": d["param_index"],
                    "function": d["function"], "core": d}
        if kind == "engine_value":
            out = {"origin": "engine_value", "reason": None, "locations": [],
                   "witnesses": self._evlist(d, name), "derivations": [],
                   "engine_api": d["api"], "core": d}
            if d.get("receiver") is not None:
                sub = self._eval(d["receiver"], d.get("receiver_name"))
                out["receiver"] = {"origin": sub["origin"],
                                   "reason": sub["reason"]}
            return out
        return {"origin": "unknown", "reason": d.get("reason"),
                "locations": [], "witnesses": [], "derivations": []}

    def use(self, node, bindings):
        """使用点求值：fresh 注册表（内联链自带指针）+ 无事件记账快照。"""
        d = self.classify(node, bindings, fresh={})
        return self._eval(d, node.get("id") if isinstance(node, dict)
                          and node.get("node") == "Name" else None)
