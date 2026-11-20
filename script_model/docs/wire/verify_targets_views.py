"""Verifier mirror of wrapper-evidence views (U04+分支覆盖). 零生产导入。

与 wire/targets_eval.py 同规则独立书写：包装描述符（alias/derived/
composite）的创建事件携带创建时点完整证据视图；_eval 读该名字的视图并
合并（同作用域覆盖/跨作用域累积并集多见证）；fresh（内联链）直接用创建
视图；事件条目带创建指针，读取时按支配关系过滤（分支内覆盖排除祖先旧
绑定、兄弟汇合保留各自见证）；unknown 沿包装传播；组合仅同区域 select
全体才继承。core 事件仍为指针载荷（engine 自持）。"""


class ViewsMixin:

    @staticmethod
    def _common_segs(a, b):
        sa, sb = a.split("/"), b.split("/")
        out = []
        for x, y in zip(sa, sb):
            if x != y:
                break
            out.append(x)
        return out

    def _dominates(self, b_ptr, a_ptr, use_ptr):
        bu = self._common_segs(b_ptr, use_ptr)
        au = self._common_segs(a_ptr, use_ptr)
        if len(bu) <= len(au) or not bu or bu[-1] != "body":
            return False
        bs, us = b_ptr.split("/"), use_ptr.split("/")
        if len(bs) <= len(bu) or len(us) <= len(bu):
            return False
        ib, iu = bs[len(bu)], us[len(bu)]
        if not (ib.isdigit() and iu.isdigit() and int(ib) <= int(iu)):
            return False
        return "branches" not in bs[len(bu):]

    def _live(self, entries, at_ptr):
        if at_ptr is None:
            return list(entries)  # 无参考点（防御）：不做支配过滤
        keep = []
        for i, e in enumerate(entries):
            if not any(self._dominates(later[2], e[2], at_ptr)
                       for later in entries[i + 1:]):
                keep.append(e)
        return keep

    def _record(self, d, name, scope, view, ptr):
        ev = d.setdefault("events", {})
        lst = ev.setdefault(name, [])
        lst[:] = [e for e in lst if e[0] != scope]
        lst.append((scope, view, ptr))

    def _keep(self, d, name, scope, view, ptr):
        if d.get("fresh"):
            d["snap"] = view
        else:
            self._record(d, name, scope, view, ptr)

    def _self_view(self, d, own_ptr, at_ptr=None):
        at = at_ptr or own_ptr
        kind = d["kind"]
        if kind == "alias":
            sub = self._eval(d["base"], d.get("src_name"), at)
            if sub["origin"] != "unknown":
                sub = dict(sub)
                sub["derivations"] = sub["derivations"] + [
                    {"op": "alias", "name": d.get("src_name"),
                     "ptrs": [own_ptr] if own_ptr else []}]
            return sub
        if kind == "derived":
            sub = self._eval(d["base"], d.get("base_name"), at)
            if sub["origin"] == "unknown":
                return sub
            sub = dict(sub)
            sub["derivations"] = sub["derivations"] + [
                {"op": d["op"], "ptrs": [own_ptr] if own_ptr else []}]
            return sub
        subs = [self._eval(x, nm, at) for x, nm in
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

    def _eval(self, d, name, at_ptr=None):
        if d is None:
            return {"origin": "unknown", "reason": "unresolved_binding",
                    "locations": [], "witnesses": [], "derivations": []}
        kind = d.get("kind")
        if kind in ("alias", "derived", "composite"):
            if d.get("fresh"):
                views = [d["snap"]]
            else:
                live = self._live(
                    [(s, v, p) for s, v, p in
                     d.get("events", {}).get(name, [])], at_ptr)
                views = [v for _s, v, _p in live]
            if not views:
                return {"origin": "unknown", "reason": "unresolved_binding",
                        "locations": [], "witnesses": [], "derivations": []}
            return self._combine(views)
        if kind == "select":
            return {"origin": "select", "reason": None,
                    "locations": list(d["locations"]),
                    "witnesses": self._evl(d, name, at_ptr),
                    "derivations": []}
        if kind == "handler_param":
            return {"origin": "handler_param", "reason": None,
                    "locations": [], "witnesses": [], "derivations": [],
                    "param_index": d["param_index"], "function": d["function"]}
        if kind == "engine_value":
            out = {"origin": "engine_value", "reason": None, "locations": [],
                   "witnesses": self._evl(d, name, at_ptr), "derivations": [],
                   "engine_api": d["api"]}
            if d.get("receiver") is not None:
                sub = self._eval(d["receiver"], d.get("receiver_name"),
                                 at_ptr)
                out["receiver"] = {"origin": sub["origin"],
                                   "reason": sub["reason"]}
            return out
        return {"origin": "unknown", "reason": d.get("reason"),
                "locations": [], "witnesses": [], "derivations": []}
