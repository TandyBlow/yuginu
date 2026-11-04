# -*- coding: utf-8 -*-
"""step-3 核验器契约自测：小夹具正例 + 同步篡改双份的行/coverage 负例。

每条负例都同步改写交付与双跑副本（越过双跑闸），因此只能由对应契约
判据拒收：行字段集/三态形态/维键序/适用性、coverage schema 与源库
元数据、错误账、三层账目。正例含合法 missing 与全部三态。
"""
import tempfile
import unittest

from .actions_fixtures import Env


class CleanFixtureTests(unittest.TestCase):
    def test_clean_fixture_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = Env(tmp)
            try:
                out = env.verify()
            except Exception as exc:  # noqa: BLE001
                self.fail(f"干净夹具应通过: {exc}")
            self.assertEqual((out["rows"], out["applicable"],
                              out["not_applicable"], out["instances"]),
                             (6, 5, 1, 6))
            self.assertEqual(out["families"], {
                "BANISH": 3, "DESTROY": 1, "SEND_TO_DECK": 1,
                "SPECIAL_SUMMON": 1})
            slot = out["dimensions"]["BANISH"]["position"]
            self.assertEqual(slot["states"], {"const": 1, "non_literal": 1,
                                              "missing": 1})
            self.assertEqual(slot["const_names"], {"POS_FACEUP": 1})
            self.assertEqual(slot["non_const_nodes"], {"Lit": 1})


class TamperMixin:
    def env(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        return Env(td.name)

    def rejected(self, env, needle, kinds=(AssertionError,)):
        with self.assertRaises(kinds) as ctx:
            env.verify()
        self.assertIn(needle, str(ctx.exception))


class CoverageContractTests(TamperMixin, unittest.TestCase):
    def test_coverage_metadata_and_errors(self):
        cases = (("schema", lambda c: c.update(schema_version=999),
                  "schema_version"),
                 ("hash", lambda c: c.update(build_zip_hash="FORGED"),
                  "build_zip_hash 与源库不符"),
                 ("inputs", lambda c: c.update(input_rows=0),
                  "input_rows 与源库行数不符"),
                 ("rows", lambda c: c.update(rows=0), "rows"),
                 ("keycheck", lambda c: c["key_check"].update(records=0),
                  "key_check 账目"),
                 ("errors", lambda c: c.update(errors=[
                     {"path": "NONEXISTENT.lua", "error": "fake"}]),
                  "errors=[]"))
        for label, mutate, needle in cases:
            with self.subTest(label):
                env = self.env()
                env.tamper_coverage(mutate)
                self.rejected(env, needle)

    def test_coverage_states_tampered(self):
        env = self.env()

        def mutate(cov):
            cov["dimensions"]["BANISH"]["position"]["states"]["const"] = 2
        env.tamper_coverage(mutate)
        self.rejected(env, "coverage 维度重算不符")

    def test_single_copy_tamper_caught_by_determinism(self):
        env = self.env()
        path = env.art / "semantics-actions.jsonl"
        path.write_text(path.read_text(encoding="utf-8") + "\n",
                        encoding="utf-8")
        self.rejected(env, "双跑不一致")


class RowContractTests(TamperMixin, unittest.TestCase):
    def _first(self, rows, atom):
        return next(r for r in rows if r["atom_type"] == atom)

    def test_extra_row_field(self):
        env = self.env()
        env.tamper_rows(lambda rows: rows[0].update(unexpected="x"))
        self.rejected(env, "行字段集不符")

    def test_state_shapes(self):
        def _state(rows, lit):
            for row in rows:
                for st in row["dimensions"].values():
                    if st["lit"] == lit:
                        return st
            self.fail(f"夹具缺 {lit} 维状态")

        def bogus_lit(rows):
            self._first(rows, "BANISH")["dimensions"]["position"] \
                .update(lit="guessed")

        def empty_const(rows):
            _state(rows, "const")["value"] = ""

        def missing_ptr(rows):
            _state(rows, "missing")["ptr"] = "/x"

        for mutate, needle in ((bogus_lit, "三态标签"),
                               (empty_const, "const 值"),
                               (missing_ptr, "missing 不得有指针")):
            with self.subTest(needle):
                env = self.env()
                env.tamper_rows(mutate)
                self.rejected(env, needle)

    def test_dimension_order_and_applicability(self):
        env = self.env()

        def order(rows):
            row = self._first(rows, "SPECIAL_SUMMON")
            row["dimensions"] = dict(reversed(
                list(row["dimensions"].items())))
        env.tamper_rows(order)
        self.rejected(env, "维键序不符")

        env = self.env()

        def dim_off(rows):
            self._first(rows, "BANISH")["applicable"] = False
        env.tamper_rows(dim_off)
        self.rejected(env, "适用行标记")

        env = self.env()

        def no_dim_on(rows):
            self._first(rows, "DESTROY")["applicable"] = True
        env.tamper_rows(no_dim_on)
        self.rejected(env, "无维族行形态")


if __name__ == "__main__":
    unittest.main()
