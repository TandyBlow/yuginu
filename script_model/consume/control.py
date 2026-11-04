"""有预算的控制流：数值/表循环、while/repeat、break 与条件路径。"""
import math

from .evalexpr import Env, eval_expr, expand_values
from .operations import number, truth
from .tables import ArrayIterator


class BreakEx(Exception):
    pass


class ControlMixin:
    def _condition(self, x, env, site):
        value = eval_expr(x, env, self, site)
        result = truth(value)
        if result is not None:
            return result
        n = len(self.path_conditions)
        if n >= len(self.decisions):
            self.emit("pending_cond", site, cond=x, note="branch_cond_pending")
            self.halted = "branch_cond_pending"
            return None
        result = self.decisions[n]
        self.path_conditions.append({"cond": x, "site": site.to_json(),
                                     "holds": result})
        self.emit("path_assumption", site, cond=x, holds=result)
        return result

    def _if(self, s, env, site):
        for br in s["branches"]:
            cond = self._condition(br["cond"], env, site)
            if cond is None:
                return False
            if cond:
                self._block(br["body"], Env(parent=env))
                return True
        if s.get("orelse"):
            self._block(s["orelse"], Env(parent=env))
        return True

    def _loop_body(self, s, env):
        # 空循环同样消耗预算；每轮新作用域供闭包捕获。
        if self.budget <= 0:
            self._halt("budget_exceeded", s)
            return False
        self.budget -= 1
        try:
            self._block(s["body"], env)
        except BreakEx:
            return False
        return not self.halted

    def _loop(self, s, env, site):
        self.loop_depth += 1
        try:
            tag = s["node"]
            if tag == "ForNumStep":
                vals = [number(eval_expr(s[k], env, self, site))
                        for k in ("start", "stop")]
                step = number(eval_expr(s["step"], env, self, site)) if s.get("step") else 1
                if any(type(v) not in (int, float) or not math.isfinite(v)
                       for v in [*vals, step]):
                    self._halt("loop_bounds_pending", s)
                    return
                if step == 0:
                    self._halt("loop_step_zero", s)
                    return
                value, stop = vals
                while (value <= stop if step > 0 else value >= stop):
                    inner = Env(parent=env)
                    inner.declare(s["var"], value)
                    if not self._loop_body(s, inner):
                        break
                    value += step
            elif tag == "ForInStep":
                vals = expand_values(s["iter_exprs"], env, self, site)
                if not vals or not isinstance(vals[0], ArrayIterator):
                    self._halt("iterator_pending", s)
                    return
                for row in vals[0].rows():
                    inner = Env(parent=env)
                    for i, key in enumerate(s["targets"]):
                        inner.declare(key, row[i] if i < len(row) else None)
                    if not self._loop_body(s, inner):
                        break
            else:
                while not self.halted:
                    inner = Env(parent=env)
                    if tag == "WhileStep":
                        if not self._condition(s["cond"], env, site):
                            break
                    if not self._loop_body(s, inner):
                        break
                    if tag == "RepeatStep":
                        done = self._condition(s["cond"], inner, site)
                        if done is None or done:
                            break
        finally:
            self.loop_depth -= 1
