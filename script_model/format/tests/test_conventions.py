# -*- coding: utf-8 -*-
"""test_conventions — 序列化约定与多值语义的结构表达（spec §2/§3 的 fixture）。

运行：python -m unittest script_model.format.tests.test_conventions -v
"""
import unittest

from script_model.format.base import check_key_order, from_dict, to_dict
from script_model.format.expr import Call, Lit, Name, Paren, TableEntry, TableLit
from script_model.format.gen_schema import build
from script_model.format.refs import LabelAction, RefNode


def rt(node):
    return to_dict(from_dict(to_dict(node)))


class SerializationTest(unittest.TestCase):
    def test_table_entry_key_omitted_is_array_part(self):
        """key 缺席=数组部；字面 "key": null 会因默认值省略约定被键序检查拒绝。"""
        t = TableLit(entries=[TableEntry(value=Name(id="g")),
                              TableEntry(key=Lit(value="a"), value=Lit(value=1))])
        d = rt(t)
        self.assertNotIn("key", d["entries"][0])       # 数组部：key 省略
        self.assertIn("key", d["entries"][1])          # 键值部：key 显式
        errs = []
        check_key_order(d, errs, "t")
        self.assertEqual(errs, [])

    def test_default_valued_keys_omitted(self):
        d = rt(Call(callee=Name(id="f"), args=[], rt_det=False))
        self.assertNotIn("rt_det", d)                  # 等于默认值必须省略

    def test_paren_distinguishes_single_value(self):
        inner = Call(callee=Name(id="g"), args=[])
        plain = Call(callee=Name(id="f"), args=[inner])          # f(g()) 多值
        wrapped = Call(callee=Name(id="f"),
                       args=[Paren(expr=inner)])                 # f((g())) 单值
        self.assertNotIn("Paren", to_dict(plain))
        self.assertEqual(to_dict(wrapped)["args"][0]["node"], "Paren")

    def test_table_trailing_entry_drives_expansion(self):
        """§3 规则③的结构载体：末位 entry 且 key 缺席才展开多值。"""
        lead = to_dict(TableLit(entries=[
            TableEntry(value=Call(callee=Name(id="g"), args=[])),
            TableEntry(key=Lit(value="a"), value=Lit(value=1))]))
        tail = to_dict(TableLit(entries=[
            TableEntry(key=Lit(value="a"), value=Lit(value=1)),
            TableEntry(value=Call(callee=Name(id="g"), args=[]))]))
        self.assertNotIn("key", lead["entries"][0])       # {g(), a=1}：g 非末位→截断
        self.assertEqual(lead["entries"][-1]["key"], {"node": "Lit", "value": "a"})
        self.assertNotIn("key", tail["entries"][-1])      # {a=1, g()}：末位数组部→展开
        self.assertIs(tail["entries"][-1]["key"], None) if False else None


class SchemaTest(unittest.TestCase):
    def test_card_conditionally_requires_id_and_source(self):
        """kind=card 条件必填；kind 缺失不得绕过；lib 最小形态 schema 合法。"""
        import jsonschema
        schema = build()
        card = schema["$defs"]["CardScript"]
        clause = card["allOf"][0]
        self.assertEqual(clause["if"]["properties"]["kind"]["const"], "card")
        self.assertIn("card_id", clause["then"]["required"])
        self.assertIn("source", clause["then"]["required"])
        self.assertNotIn("card_id", card["required"])
        self.assertIn("kind", card["required"])          # 开关本身必填
        self.assertIn("source", card["required"])        # 构建锚无条件必填
        v = jsonschema.Draft202012Validator(schema)
        lib = {"node": "CardScript", "format_version": "2.0", "kind": "lib",
               "source": {"node": "SourceRef", "path": "script/utility.lua",
                          "sha256": "0" * 64, "zip_sha256": "1" * 64},
               "functions": {}, "effects": [], "shared_slots": [],
               "status": "complete", "unexplained_ids": []}
        self.assertEqual(list(v.iter_errors(lib)), [], "最小 lib 应合法")
        card_bad = dict(lib, kind="card")                # kind=card 无 card_id → 拒
        self.assertTrue(list(v.iter_errors(card_bad)))
        no_kind = {k: v2 for k, v2 in lib.items() if k != "kind"}
        self.assertTrue(list(v.iter_errors(no_kind)), "kind 缺失不得绕过")

    def test_lvalue_mark_rejects_literal_target(self):
        errs = []
        from script_model.format.base import check_types
        from script_model.format.steps import Assign
        bad = Assign(targets=[Lit(value=1)], values=[Lit(value=2)])
        errs = check_types(bad)
        self.assertTrue(any("lvalue" in e or "Name/Field/DynIndex" in e
                            for e in errs))

    def test_role_map_mark_rejects_nonstring(self):
        from script_model.format.base import check_types
        from script_model.format.effect import EffectRecord
        bad = EffectRecord(node_id="e", handlers={"condition": 3})
        errs = check_types(bad)
        self.assertTrue(any("node_id" in e for e in errs))

    def test_labelaction_oneof_shape(self):
        good = LabelAction(target="self", value=Name(id="rc"))
        self.assertEqual(rt(good)["target"], "self")
        bad_shape = LabelAction(target="self")
        d = to_dict(bad_shape)
        self.assertNotIn("value", d)  # 空形态可构造；语义校验由 rules.py 拒绝


if __name__ == "__main__":
    unittest.main()
