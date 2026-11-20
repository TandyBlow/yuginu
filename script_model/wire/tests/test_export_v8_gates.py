# -*- coding: utf-8 -*-
"""v8 负例（单元级）：attach 联表闸的阶段映射，与 gate 拒收/选集契约。"""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from ..export_params import ParamError, attach
from ..export_v8 import run_export_v8
from .reasons_fixtures import const, expression_card, name
from .v8_fixtures import COV, Env


class AttachUnitTests(unittest.TestCase):
    def test_stage_mapping_and_join_gates(self):
        doc, record = expression_card(const("SEQ_DECKTOP"),
                                      atom="SEND_TO_DECK")
        with self.assertRaises(ParamError) as ctx:
            attach(doc, "script/c1.lua",
                   [dict(record, path="script/c1.lua",
                         site="/functions/nope/body/body/0/expr")])
        self.assertEqual(ctx.exception.stage, "actions")
        doc2, rec2 = expression_card(
            {"node": "BinOp", "op": "", "lhs": name("a"),
             "rhs": name("b")}, atom="SEND_TO_DECK")
        with self.assertRaises(ParamError) as ctx:
            attach(doc2, "script/c1.lua", [dict(rec2, path="script/c1.lua")])
        self.assertEqual(ctx.exception.stage, "reasons")
        reserved = dict(rec2, path="script/c1.lua")
        reserved["actions"] = {}
        with self.assertRaises(ParamError) as ctx:
            attach(doc2, "script/c1.lua", [reserved])
        self.assertEqual(ctx.exception.stage, "assembly")
        with self.assertRaises(ParamError) as ctx:
            attach(doc, "script/c1.lua",
                   [dict(record, path="script/c1.lua"),
                    dict(record, path="script/c1.lua")])
        self.assertEqual(ctx.exception.stage, "assembly")
        with self.assertRaises(ParamError) as ctx:
            attach(doc, "script/c1.lua",
                   [dict(record, path="script/c999.lua")])
        self.assertEqual(ctx.exception.stage, "assembly")
        self.assertIn("param_path_mismatch", str(ctx.exception))

    def test_success_embeds_and_reports_kinds(self):
        doc, record = expression_card(const("SEQ_DECKTOP"),
                                      atom="SEND_TO_DECK")
        rows = [dict(record, path="script/c1.lua")]
        kinds = attach(doc, "script/c1.lua", rows)
        self.assertEqual(rows[0]["actions"],
                         {"applicable": True, "dimensions": {
                             "sequence": {"value": "NEIGHBOR_2",
                                          "ptr": record["site"] + "/args/2",
                                          "lit": "const"}}})
        self.assertEqual(rows[0]["reasons"]["reason"],
                         {"value": "SEQ_DECKTOP", "lit": "const",
                          "ptr": record["site"] + "/args/3"})
        self.assertEqual(kinds[("script/c1.lua", record["site"],
                                "SEND_TO_DECK")],
                         {"dims": {"sequence": "ConstRef"},
                          "root": "ConstRef"})


class GateTests(unittest.TestCase):
    def test_refusals_leave_zero_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = Env(tmp)
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(run_export_v8(env.db, str(Path(tmp) / "e"),
                                               cards=[]),
                                 (2, "empty_selection"))
                self.assertEqual(run_export_v8(env.db, str(Path(tmp) / "f"),
                                               expect_zip="FORGED"),
                                 (2, "build_zip_hash_mismatch"))
                missing = run_export_v8(env.db, str(Path(tmp) / "m"),
                                        cards=[999])
            self.assertEqual(missing, (2, "cards_not_found"))
            for name in ("e", "f", "m"):
                self.assertFalse((Path(tmp) / name).exists())

    def test_selection_summary_and_run_cards(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = Env(tmp)
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(run_export_v8(env.db, str(Path(tmp) / "s1"),
                                               cards=[1]), (0, None))
            cov = json.loads((Path(tmp) / "s1" / COV)
                             .read_text(encoding="utf-8"))
            run = json.loads((Path(tmp) / "s1" / "run.json")
                             .read_text(encoding="utf-8"))
            self.assertEqual(run["cards"], [1])
            self.assertEqual(cov["parameters_summary"]["rows"], 8)
            self.assertEqual(cov["meta"]["cards_selected_only"], True)


if __name__ == "__main__":
    unittest.main()
