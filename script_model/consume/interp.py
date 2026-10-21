# -*- coding: utf-8 -*-
"""consume.interp — 步骤执行器：按 V2 函数体执行装配，索引只记账不重放。

- 执行序唯一依据：top_body 与被调函数体的步骤（契约 §2）；effects 索引
  仅用于认领（claim）与对账，handlers/labels/view/op_info 不当独立写操作；
- 直线装配：块/局部声明/赋值/调用/返回/字面量条件分支；循环与 goto 显式
  unsupported（放行顺序第 3 步），待求值分支条件保留待解析（C7）；
- 每步预算递减，超限即停并留诊断，不静默吞控制流；
- 动作只执行一次：同一次 Set*/RegisterEffect 只在步骤流中发生。
"""
from .calls import CallMixin, ReturnEx
from .evalexpr import Env, eval_expr, expand_values
from .values import (AuxTable, CardRef, EffectInstance, FunctionValue,
                     PendingValue, ScriptTable, Site, SymbolicConst)

_MAX_STEPS = 20000

class Interp(CallMixin):
    def __init__(self, script, registry, card_id=None):
        self.script, self.registry = script, registry
        self.card_id = card_id or script.get("card_id")
        self.path = script.get("source", {}).get("path", "")
        self.cur_path = self.path
        self.functions = script.get("functions") or {}
        self.records = {e["node_id"]: e for e in script.get("effects", [])}
        prefix = _table_prefix(self.functions, self.card_id)
        self.self_table = ScriptTable(prefix, self.functions, self.path)
        self.globals = Env()
        for name in (prefix, f"c{self.card_id}"):
            self.globals.declare(name, self.self_table)
        self.globals.declare("aux", AuxTable(registry))
        self.globals.declare("Auxiliary", registry.aux_table())
        self.events, self.instances, self.claimed = [], [], {}
        self.unresolved, self.unsupported = [], []
        self.fn_key, self.budget, self.halted = None, _MAX_STEPS, None

    # —— 事件与认领 ——————————————————————————————
    def emit(self, kind, site, **payload):
        ev = {"seq": len(self.events), "kind": kind, "path": site.path,
              "fn": site.fn, "span": site.span}
        ev.update(payload)
        self.events.append(ev)

    def site(self, span, var=None):
        return Site(self.cur_path, self.fn_key, span, var)

    def register_instance(self, inst, site):
        self.instances.append(inst)
        self.emit("create", site, effect=inst.id, origin=inst.origin,
                  card=inst.card.card_id if isinstance(inst.card, CardRef)
                  else None)
        return inst

    def unresolved_register(self, x, site, reason, effect=None):
        self.unresolved.append({"call": x, "reason": reason,
                                "span": site.span, "site": site.to_json()})
        self.emit("register_unresolved", site, reason=reason)

    # —— 入口 ————————————————————————————————
    def run(self):
        entry = [k for k in self.functions if k.endswith(".initial_effect")]
        top = self.script.get("top_body") or {"node": "Block", "body": []}
        env = Env(parent=self.globals)
        try:
            self._block(top, env)
            if entry and not self.halted:
                self.fn_key = entry[0]
                fndef = self.functions[entry[0]]
                fv = FunctionValue(entry[0], fndef.get("params") or [],
                                   fndef["body"], capture=self.globals,
                                   path=self.path, fn_key=entry[0])
                self._call(fv, [CardRef(self.card_id)], self.site(None))
        except ReturnEx:  # 顶层 return 合法终止
            pass
        return self

    # —— 步骤 —————————————————————————————————
    def _block(self, block, env):
        for step in (block.get("body") or []):
            if self.budget <= 0:
                self._halt("budget_exceeded", step)
                return
            self.budget -= 1
            self._step(step, env)
            if self.halted:
                return

    def _halt(self, reason, step):
        site = self.site(step.get("span"))
        self.unsupported.append({"reason": reason, "node": step["node"],
                                 "site": site.to_json()})
        self.emit("unsupported", site, reason=reason, node=step["node"])
        self.halted = self.halted or reason

    def _step(self, s, env):
        tag = s["node"]
        site = self.site(s.get("span"))
        if tag == "LocalAssign":
            vals = expand_values(s.get("values") or [], env, self, site)
            for i, t in enumerate(s["targets"]):
                v = vals[i] if i < len(vals) else None
                if isinstance(v, EffectInstance) and v.site.var is None:
                    v.site.var = t["id"]
                env.declare(t["id"], v)
                self._claim_var(t["id"], v, site)
        elif tag == "Assign":
            vals = expand_values(s.get("values") or [], env, self, site)
            for i, t in enumerate(s["targets"]):
                v = vals[i] if i < len(vals) else None
                self._assign_to(t, v, env, site)
        elif tag == "CallStep":
            eval_expr(s["expr"], env, self, site)
            self.emit("call", site, expr=s["expr"].get("node"))
        elif tag == "DoStep":
            self._block(s["body"], Env(parent=env))
        elif tag == "IfStep":
            if not self._if(s, env, site):
                return
        elif tag == "ReturnStep":
            raise ReturnEx(expand_values(s.get("values") or [], env, self,
                                         site))
        elif tag == "LocalFuncDef":
            env.declare(s["name"], FunctionValue(s["name"], s["func"]["params"],
                        s["func"]["body"], capture=env, path=self.path))
        elif tag == "LabelStep":
            pass
        else:
            self._halt("unsupported_control_flow", s)

    def _if(self, s, env, site):
        for br in s["branches"]:
            cond = eval_expr(br["cond"], env, self, site)
            if isinstance(cond, (PendingValue, SymbolicConst)):
                self.emit("pending_cond", site, cond=br["cond"],
                          note="branch_cond_pending")
                self.halted = self.halted or "branch_cond_pending"
                return False
            if cond is not None and cond is not False:
                self._block(br["body"], Env(parent=env))
                return True
        if s.get("orelse"):
            self._block(s["orelse"], Env(parent=env))
        return True

    def _assign_to(self, t, v, env, site):
        if t["node"] == "Name":
            if isinstance(v, EffectInstance) and v.site.var is None:
                v.site.var = t["id"]
            env.set(t["id"], v)
            self._claim_var(t["id"], v, site)
        elif t["node"] == "Field":
            obj = eval_expr(t["obj"], env, self, site)
            if isinstance(obj, ScriptTable):
                obj.fields[t["name"]] = v
            else:
                self.emit("field_write_pending", site,
                          obj=t["obj"], name=t["name"])
        elif isinstance(v, EffectInstance):
            v.path_cond = "dynindex_write"
        else:
            self.emit("field_write_pending", site, target=t["node"])

    def _cands(self, var, fn):
        short = fn.rsplit(".", 1)[-1] if fn else ""
        return [c for c in (var, f"{var}@{short}") if var]

    def _claim_var(self, var, v, site):
        if not isinstance(v, EffectInstance):
            return  # 待求值/非效果绑定不冒充已执行装配
        if site.path != self.path:
            return  # 库函数体内的同名局部不认领卡侧记录（e1 撞名）
        for cand in self._cands(var, site.fn):
            if cand in self.records and cand not in self.claimed:
                self.claimed[cand] = {"effect": v.id,
                                      "site": site.to_json()}

    def claim_for(self, node_id):
        return self.claimed.get(node_id)


def _table_prefix(functions, card_id):
    from collections import Counter
    heads = Counter(k.split(".", 1)[0] for k in functions if "." in k)
    if heads:
        return heads.most_common(1)[0][0]
    return f"c{card_id}"
