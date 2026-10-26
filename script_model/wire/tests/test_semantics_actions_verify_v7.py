# -*- coding: utf-8 -*-
"""step-3 v7 基准与镜像结构自测：重复/缺行/缺对照字段、无维行 site 回查、
坏 ConstRef 与槽内原始 null 拒收、missing 不入 non_const_nodes。
"""
import sys
import tempfile
import unittest
from pathlib import Path

_HERE = Path(__file__).resolve()
sys.path.insert(0, str(_HERE.parents[2] / "docs" / "wire"))
import verify_actions_contract as C  # noqa: E402
import verify_actions_mirror as M  # noqa: E402

from .actions_fixtures import Env  # noqa: E402
from .test_semantics_actions import duel, name  # noqa: E402


class V7BaselineTests(unittest.TestCase):
    def env(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        return Env(td.name)

    def rejected(self, env, needle, kinds=(AssertionError,)):
        with self.assertRaises(kinds) as ctx:
            env.verify()
        self.assertIn(needle, str(ctx.exception))

    def test_duplicate_identity_row(self):
        env = self.env()

        def dup(rows):
            rows.append(dict(rows[0]))
        env.tamper_v7(dup)
        self.rejected(env, "v7 重复身份行")

    def test_row_count_mismatch(self):
        env = self.env()
        env.tamper_v7(lambda rows: rows.pop())
        self.rejected(env, "v7 与产物行数不等")

    def test_evidence_field_removed(self):
        env = self.env()

        def strip(rows):
            next(r for r in rows if "pos_expr" in r).pop("pos_expr")
        env.tamper_v7(strip)
        self.rejected(env, "v7 缺对照字段")


class NoDimensionIdentityTests(unittest.TestCase):
    def test_unresolvable_no_dimension_site(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        env = Env(td.name)
        bad = "/functions/c2.op/body/body/9/expr"

        def swap(rows):
            for row in rows:
                if row["atom_type"] == "DESTROY":
                    row["site"] = bad
        env.tamper_rows(swap)
        env.tamper_v7(swap)
        with self.assertRaises(IndexError) as ctx:
            env.verify()
        self.assertIn("index out of range", str(ctx.exception))


class MirrorStructureTests(unittest.TestCase):
    def _dimension(self, *args):
        call = duel("Remove", name("g"), *args)
        script = {"functions": {"c1.op": {"body": {"body": [
            {"node": "CallStep", "expr": call}]}}}}
        site = "/functions/c1.op/body/body/0/expr"
        self.assertEqual(M.identity(script, site, "c1.op")["node"], "Call")
        return M.dimension(script, site, "BANISH")

    def test_bad_constref_rejected(self):
        with self.assertRaises(ValueError):
            self._dimension({"node": "ConstRef", "name": ""})
        with self.assertRaises(ValueError):
            self._dimension({"node": "ConstRef"})

    def test_raw_null_and_scalars_rejected(self):
        for bad in (None, 17, "POS_FACEUP", {}, {"node": 1}, {"node": ""}):
            with self.subTest(repr(bad)):
                with self.assertRaises(ValueError):
                    self._dimension(bad)

    def test_legal_tri_state_mirror(self):
        states, kinds = self._dimension({"node": "Lit", "value": None})
        self.assertEqual(states["position"]["lit"], "non_literal")
        self.assertEqual(kinds["position"], "Lit")
        node = {"node": "CallStep",
                "expr": duel("Remove", name("g"))}  # 缺参（args 长度不足）
        script = {"functions": {"c1.op": {"body": {"body": [node]}}}}
        states, kinds = M.dimension(script, "/functions/c1.op/body/body/0/expr",
                                    "BANISH")
        self.assertEqual(states["position"], {"value": None, "ptr": None,
                                              "lit": "missing"})
        self.assertIsNone(kinds["position"])

    def test_missing_not_counted_in_non_const_nodes(self):
        rows = [{"applicable": True, "path": "p", "site": "/x",
                 "atom_type": "BANISH",
                 "dimensions": {"position": {"value": None, "ptr": None,
                                             "lit": "missing"}}}]
        kinds = {("p", "/x", "BANISH"): {"position": None}}
        _by, dims, instances = C.retally(rows, kinds)
        self.assertEqual(instances, 1)
        slot = dims["BANISH"]["position"]
        self.assertEqual(slot["non_const_nodes"], {})
        self.assertEqual(slot["states"]["missing"], 1)


if __name__ == "__main__":
    unittest.main()
