# -*- coding: utf-8 -*-
"""wire.targets_eval — 来源链求值（使用点快照），Engine 的求值混入。

_eval 沿描述符链按消耗名递归：alias/derived/composite 包装贡献派生步
（指针取使用点事件快照或 fresh 自带指针），unknown 沿包装传播；composite
仅当全部输入为同区域 select 才继承来源，否则 mixed_composition；core
给出 origin/区域/见证。所有证据均为使用点时点视图——未来事件不入账。
"""


class EvalMixin:

    def _eval(self, d, name):
        """链求值（使用点快照）：origin/理由/区域/见证/派生按消耗名冻结。"""
        if d is None:
            return {"origin": "unknown", "reason": "unresolved_binding",
                    "locations": [], "witnesses": [], "derivations": []}
        kind = d.get("kind")
        if kind == "alias":
            sub = self._eval(d["base"], d.get("src_name"))
            if sub["origin"] != "unknown":
                sub["derivations"] = sub["derivations"] + [
                    {"op": "alias", "name": d.get("src_name"),
                     "ptrs": self._evlist(d, name)}]
            return sub
        if kind == "derived":
            sub = self._eval(d["base"], d.get("base_name"))
            if sub["origin"] == "unknown":
                return sub  # unknown 沿包装传播（E04）
            sub["derivations"] = sub["derivations"] + [
                {"op": d["op"], "ptrs": self._evlist(d, name)}]
            return sub
        if kind == "composite":
            subs = [self._eval(inp, nm) for inp, nm in
                    zip(d["base"], d.get("input_names") or [])]
            step = {"op": "Group.FromCards", "ptrs": self._evlist(d, name),
                    "inputs": [{"origin": s["origin"],
                                "locations": s["locations"],
                                "reason": s["reason"]} for s in subs]}
            heads = {(s["origin"], tuple(s["locations"])) for s in subs}
            if len(heads) == 1 and subs[0]["origin"] == "select":
                return {"origin": "select", "reason": None,
                        "locations": list(subs[0]["locations"]),
                        "witnesses": sorted({w for s in subs
                                             for w in s["witnesses"]}),
                        "derivations": [step], "core": subs[0].get("core")}
            return {"origin": "unknown", "reason": "mixed_composition",
                    "locations": [], "witnesses": [], "derivations": [step]}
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
