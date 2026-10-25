"""Verifier mirror of wrapper-evidence views (U04). 零生产导入。

与 wire/targets_eval.py 同规则独立书写：包装描述符（alias/derived/
composite）的创建事件携带创建时点完整证据视图；_eval 读该名字的视图并
合并（同作用域覆盖/跨作用域累积并集多见证）；fresh（内联链）直接用创建
视图；unknown 沿包装传播；组合仅同区域 select 全体才继承。core 事件仍
为指针载荷（engine 自持）。"""


class ViewsMixin:

    def _record(self, d, name, scope, view):
        ev = d.setdefault("events", {})
        lst = ev.setdefault(name, [])
        lst[:] = [e for e in lst if e[0] != scope]
        lst.append((scope, view))

    def _keep(self, d, name, scope, view, ptr):
        if d.get("fresh"):
            d["snap"] = view
        else:
            self._record(d, name, scope, view)

    def _self_view(self, d, own_ptr):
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
                return sub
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
                    "witnesses": self._evl(d, name), "derivations": []}
        if kind == "handler_param":
            return {"origin": "handler_param", "reason": None,
                    "locations": [], "witnesses": [], "derivations": [],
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
