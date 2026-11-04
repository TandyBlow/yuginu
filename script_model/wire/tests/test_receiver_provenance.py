"""Receiver-provenance negatives from the ① reviews, plus recall guards.
反例：过期 native/复合语句共用入口 env/缺位与同时赋值/math.max·GetLabelObject·
table 返回值不可证；守卫：既有可证放行不因收紧而丢。"""
import unittest

from script_model.wire import receiver_provenance as rp, summon_groups
from script_model.wire.context import effect_refs

ORIG = summon_groups.blockers


def name(n):
    return {"node": "Name", "id": n}


def field(obj, key):
    return {"node": "Field", "obj": name(obj), "name": key}


def call(obj, method, *args):
    return {"node": "Call", "callee": {"node": "Field", "obj": name(obj),
                                       "name": method}, "args": list(args)}


def invoke(obj_expr, method="custom"):
    return {"node": "Invoke", "obj": obj_expr, "method": method, "args": []}


def step(expr):
    return {"node": "CallStep", "span": 5, "expr": expr}


def assign(targets, values):
    return {"node": "LocalAssign", "targets": [name(t) for t in targets],
            "values": list(values)}


def reassign(targets, values):
    """Assign：对既有变量/字段赋值（非局部声明）；targets 为名或节点。"""
    return {"node": "Assign",
            "targets": [name(t) if isinstance(t, str) else t
                        for t in targets],
            "values": list(values)}


def if_step(*branches, orelse=None):
    node = {"node": "IfStep", "branches": [
        {"cond": name("cond"), "body": {"node": "Block", "body": list(b)}}
        for b in branches]}
    if orelse is not None:
        node["orelse"] = {"node": "Block", "body": list(orelse)}
    return node


def while_step(cond, *body):
    return {"node": "WhileStep", "cond": cond,
            "body": {"node": "Block", "body": list(body)}}


def fn(*steps, params=()):
    return {"params": list(params), "varargs": False,
            "body": {"node": "Block", "body": list(steps)}}


def script(functions, effects=None):
    return {"card_id": 1, "functions": functions, "top_body": {},
            "effects": effects or [], "source": {"path": "script/c1.lua"}}


def callname(f, *args):
    return {"node": "Call", "callee": {"node": "Name", "id": f},
            "args": list(args)}


def funclit(*body):
    return {"node": "FuncLit", "params": [], "varargs": False,
            "body": {"node": "Block", "body": list(body)}}


def handler_card(body):
    return script({"op": fn(*body, params=("g", "tp"))},
                  effects=[{"handlers": {"operation": "fn/op"}}])


def classes(card_script):
    """全函数全部 Invoke 站点分类（镜像 blockers 逐语句入口）。"""
    snaps = rp.build_env(card_script, effect_refs(card_script))
    out = []
    for fname, fndef in card_script["functions"].items():
        root = f"/functions/{fname}/body"
        for i, st in enumerate(fndef["body"]["body"]):
            out += rp.step_invoke_classes(st, f"{root}/body/{i}", snaps)
    return out


class ReceiverProvenanceTests(unittest.TestCase):
    def test_branch_write_invalidates_outer_native(self):
        # 反例1：if cond then g=obj.foo() end; g:custom() —— 构造出口降级
        body = [assign(["g"], [call("Duel", "GetMatchingGroup")]),
                if_step([assign(["g"], [call("obj", "foo")])]),
                step(invoke(name("g")))]
        self.assertEqual(classes(script({"f": fn(*body)})),
                         ["blocked_unprovable"])

    def test_compound_statement_uses_owning_statement_env(self):
        # 反例2：if cond then g=obj.foo(); g:custom() end —— 内层调用按体内时点
        body = [assign(["g"], [call("Duel", "GetMatchingGroup")]),
                if_step([assign(["g"], [call("obj", "foo")]),
                         step(invoke(name("g")))])]
        self.assertEqual(classes(script({"f": fn(*body)})),
                         ["blocked_user_value"])

    def test_positional_multi_assign_keeps_front_classes(self):
        # 反例3：g,b,c=cfg.value,1 —— 前位保留各自右值，缺位才末值展开
        body = [assign(["g", "b", "c"], [field("cfg", "value"),
                                         {"node": "Lit", "value": 1}]),
                step(invoke(name("g"))), step(invoke(name("b")))]
        self.assertEqual(classes(script({"f": fn(*body)})),
                         ["blocked_unprovable", "passed_native"])

    def test_simultaneous_assign_reads_pre_assignment_env(self):
        # x,g=Duel.X(),x —— g 取赋值前的 x（unknown），不得边写边读拿 native
        body = [assign(["x"], [field("cfg", "value")]),
                reassign(["x", "g"], [call("Duel", "GetMatchingGroup"),
                                      name("x")]),
                step(invoke(name("g")))]
        self.assertEqual(classes(script({"f": fn(*body)})),
                         ["blocked_unprovable"])

    def test_loop_writes_degrade_after_and_across_iterations(self):
        body = [assign(["g"], [call("Duel", "GetMatchingGroup")]),
                while_step(name("cond"), assign(["g"], [call("obj", "foo")])),
                step(invoke(name("g")))]
        self.assertEqual(classes(script({"f": fn(*body)})),
                         ["blocked_unprovable"])

    def test_closure_body_counts_as_potential_outer_write(self):
        body = [assign(["g"], [call("Duel", "GetMatchingGroup")]),
                {"node": "LocalFuncDef", "name": "h",
                 "func": {"node": "FuncLit", "params": [], "varargs": False,
                          "body": {"node": "Block",
                                   "body": [assign(["g"],
                                                   [call("obj", "foo")])]}}},
                step(invoke(name("g")))]
        self.assertEqual(classes(script({"f": fn(*body)})),
                         ["blocked_unprovable"])

    def test_static_call_return_rules_match_invoke_semantics(self):
        # math.max/min 单实参原样返回该值，可为用户对象——按实参来源判
        for api in ("max", "min"):
            with self.subTest(api=api):
                body = [assign(["g"], [call("math", api,
                                            field("cfg", "value"))]),
                        step(invoke(name("g")))]
                self.assertEqual(classes(script({"f": fn(*body)})),
                                 ["blocked_unprovable"])
        # Effect.GetLabelObject(e)：静态 Call 与 e:GetLabelObject() 同一降级
        effects = [{"handlers": {"operation": "fn/op"}}]
        body = [assign(["g"], [call("Effect", "GetLabelObject", name("e"))]),
                step(invoke(name("g")))]
        self.assertEqual(classes(script({"op": fn(*body, params=("e",))},
                                        effects=effects)),
                         ["blocked_unprovable"])
        # 守卫：实参可证 native 的 math.max 仍 native
        body = [assign(["g"], [call("math", "max", {"node": "Lit", "value": 1},
                                      {"node": "Lit", "value": 2})]),
                step(invoke(name("g")))]
        self.assertEqual(classes(script({"f": fn(*body)})), ["passed_native"])

    def test_table_return_values_are_not_native(self):
        # table.remove/unpack 返回表元素，可为用户对象——不得凭 ENGINES 判 native
        for api in ("remove", "unpack"):
            with self.subTest(api=api):
                body = [assign(["g"], [call("table", api, name("cfg"))]),
                        step(invoke(name("g")))]
                self.assertEqual(classes(script({"f": fn(*body)})),
                                 ["blocked_unprovable"])
        # 守卫：返回值证明白名单内的命名空间仍 native
        body = [assign(["g"], [call("Duel", "GetMatchingGroup")]),
                step(invoke(name("g")))]
        self.assertEqual(classes(script({"f": fn(*body)})), ["passed_native"])

    def test_native_group_chains_still_release(self):
        # 守卫：g=Duel.GetMatchingGroup(); g:GetFirst() —— 不得误伤
        body = [assign(["g"], [call("Duel", "GetMatchingGroup")]),
                step(invoke(name("g"), "GetFirst"))]
        self.assertEqual(classes(script({"f": fn(*body)})), ["passed_native"])

    def test_handler_parameters_are_native_and_downgrade_table_holds(self):
        # 守卫：handler 形参 e 可证 native；GetLabelObject 值降级 UNKNOWN
        effects = [{"handlers": {"operation": "fn/op"}}]
        chain = invoke(invoke(name("e"), "GetHandler"), "IsStatus")
        label = step(invoke(invoke(name("e"), "GetLabelObject")))
        body = [step(chain), label]
        self.assertEqual(classes(script({"op": fn(*body, params=("e",))},
                                        effects=effects)),
                         ["passed_native", "passed_native",
                          "blocked_unprovable", "passed_native"])
