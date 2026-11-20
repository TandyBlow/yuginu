# -*- coding: utf-8 -*-
"""consume.interp — 步骤执行器：按 V2 函数体执行装配，索引只记账不重放。

- 执行序唯一依据：top_body 与被调函数体的步骤（契约 §2）；effects 索引
  仅用于认领（claim）与对账，handlers/labels/view/op_info 不当独立写操作；
- 块/局部声明/赋值/调用/返回及有界循环；未知条件保留候选路径（C7），
  未知循环边界与 goto 明确留待求值/unsupported；
- 每步预算递减，超限即停并留诊断，不静默吞控制流；
- 动作只执行一次：同一次 Set*/RegisterEffect 只在步骤流中发生。
"""
from .calls import CallMixin, ReturnEx
from .control import BreakEx, ControlMixin
from .claims import ClaimMixin
from .evalexpr import Env, eval_expr, expand_values
from .values import (AuxTable, CardRef, EffectInstance, FunctionValue,
                     PendingValue, ScriptTable, Site, SymbolicConst)
from .tables import TableValue
from .operations import number

_MAX_STEPS = 20000

class Interp(CallMixin, ControlMixin, ClaimMixin):
    def __init__(self, script, registry, card_id=None, adapter=None):
        self.script, self.registry = script, registry
        self.adapter = adapter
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
        self.executed_functions = set()
        self.unresolved, self.unsupported = [], []
        self.fn_key, self.budget, self.halted = None, _MAX_STEPS, None
        self.call_serial, self.loop_depth = 0, 0
        self.call_depth = 0
        self.decisions, self.path_conditions, self.alternatives = (), [], []
        self.path_limit_reached = False

    # —— 事件与认领 ——————————————————————————————
    def emit(self, kind, site, **payload):
        ev = {"seq": len(self.events), "kind": kind, "path": site.path,
              "fn": site.fn, "span": site.span}
        ev.update(payload)
        if self.path_conditions:
            ev["path_conditions"] = list(self.path_conditions)
        self.events.append(ev)

    def site(self, span, var=None):
        return Site(self.cur_path, self.fn_key, span, var)

    def register_instance(self, inst, site):
        if self.adapter:
            self.adapter.create(inst, site)
        inst.path_cond = list(self.path_conditions) or None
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
    def run(self, explore=True):
        entry = [k for k in self.functions if k.endswith(".initial_effect")]
        top = self.script.get("top_body") or {"node": "Block", "body": []}
        env = Env(parent=self.globals)
        self.script_env = env
        try:
            self._block(top, env)
            if entry and not self.halted:
                self.fn_key = entry[0]
                fndef = self.functions[entry[0]]
                fv = FunctionValue(entry[0], fndef.get("params") or [],
                                   fndef["body"], capture=env,
                                   path=self.path, fn_key=entry[0])
                self._call(fv, [CardRef(self.card_id)], self.site(None))
        except ReturnEx:  # 顶层 return 合法终止
            pass
        if explore:
            from .paths import expand_paths
            expand_paths(self)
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
                        s["func"]["body"], capture=env, path=self.cur_path))
        elif tag in ("ForNumStep", "ForInStep", "WhileStep", "RepeatStep"):
            self._loop(s, env, site)
        elif tag == "BreakStep":
            if self.loop_depth:
                raise BreakEx()
            self._halt("break_outside_loop", s)
        elif tag == "LabelStep":
            pass
        else:
            self._halt("unsupported_control_flow", s)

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
            elif isinstance(obj, TableValue):
                obj.set(t["name"], v)
            else:
                self.emit("field_write_pending", site,
                          obj=t["obj"], name=t["name"])
        elif t["node"] == "DynIndex":
            obj = eval_expr(t["obj"], env, self, site)
            key = eval_expr(t["key"], env, self, site)
            if isinstance(obj, TableValue) and not isinstance(key, PendingValue):
                obj.set(number(key), v)
            else:
                self.emit("field_write_pending", site, target=t["node"])
        else:
            self.emit("field_write_pending", site, target=t["node"])

def _table_prefix(functions, card_id):
    from collections import Counter
    heads = Counter(k.split(".", 1)[0] for k in functions if "." in k)
    if heads:
        return heads.most_common(1)[0][0]
    return f"c{card_id}"
