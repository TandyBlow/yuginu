# -*- coding: utf-8 -*-
"""step-3 身份闸：全部行（含无维族）的调用形态/族方法校验、RFC6901 转义。

无维行与有维行同一闸：site 指针 + 函数段解码后与 function 相符 +
Duel 调用形态 + 族对应方法 + args 列表。转义函数键（~0/~1）按 RFC6901
解码一次后比较，不双重解码。
"""
import unittest

from .export_fixtures import _step
from .test_export_sem import _op
from .test_semantics_actions import duel, lit, name
from .test_semantics_actions_negatives import Harness


class IdentityGateTests(Harness):
    def test_bad_site_on_no_dimension_row(self):
        script = _op(1, _step(duel("Destroy", name("g"))))
        for label, site, token in (
                ("null", None, "record_without_site"),
                ("bad_ptr", "/functions/c1.op/body/body/9/expr", "IndexError"),
                ("fn_mismatch", "/functions/c1.tgop/body/body/0/expr",
                 "site_function_mismatch")):
            with self.subTest(label):
                record = {"atom_type": "DESTROY", "function": "c1.op",
                          "site": site, "span": 5}
                code, rows, cov = self.run_cards([script],
                                                 override=[record],
                                                 tag=label)
                self.assertEqual((code, rows), (1, []))
                self.assertIn(token, cov["errors"][0]["error"])

    def test_no_dimension_call_identity(self):
        cases = (
            ("not_call", _op(4, _step(lit(1))),
             "/functions/c4.op/body/body/0/expr", "site_not_call"),
            ("api_mismatch", _op(5, _step(duel("Draw", name("tp"), lit(1)))),
             "/functions/c5.op/body/body/0/expr", "site_api_mismatch"),
            ("function_def", _op(6, _step(duel("Destroy", name("g")))),
             "/functions/c6.op", "site_not_call"),
        )
        for tag, script, site, token in cases:
            with self.subTest(tag):
                function = script["source"]["path"].split("/")[-1][:-4]                     + ".op"
                record = {"atom_type": "DESTROY", "function": function,
                          "site": site, "span": 5}
                code, rows, cov = self.run_cards([script], override=[record],
                                                 tag=tag)
                self.assertEqual((code, rows), (1, []))
                self.assertIn(token, cov["errors"][0]["error"])

    def test_escaped_function_key_driver(self):
        from .actions_fixtures import escaped_function_card
        code, rows, cov = self.run_cards([escaped_function_card()],
                                         tag="esc")
        self.assertEqual((code, cov["errors"]), (0, []))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["function"], "c908.op~alias/1")
        self.assertEqual(rows[0]["site"],
                         "/functions/c908.op~0alias~11/body/body/0/expr")
        self.assertEqual(rows[0]["dimensions"]["position"]["value"],
                         "POS_FACEUP")

    def test_valid_no_dimension_row_passes(self):
        script = _op(1, _step(duel("Destroy", name("g"))))
        code, rows, cov = self.run_cards([script])
        self.assertEqual((code, len(rows)), (0, 1))
        self.assertEqual((rows[0]["applicable"], rows[0]["dimensions"]),
                         (False, {}))
        self.assertEqual(cov["errors"], [])


