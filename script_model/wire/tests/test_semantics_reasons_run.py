"""REASON driver isolation, accounting, identities and DB-only CLI execution."""
import contextlib
import io
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from .. import reasons_run
from .actions_fixtures import read_jsonl
from .export_fixtures import _make_db, _step
from .reasons_fixtures import (COV, ROW, Env, binop, const, duel, expression_card,
                               name, scripts)


class ReasonRunTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def test_real_full_chain_census_and_old_export_baseline(self):
        env = Env(self.root)
        result = env.verify()
        self.assertEqual(result["rows"], 14)
        self.assertEqual(result["applicable"], 11)
        self.assertEqual(len(result["by_family"]), 12)
        row = next(r for r in env.rows if r["atom_type"] == "SEARCH")
        peer = next(r for r in env.rows if r["atom_type"] == "SEND_TO_HAND")
        self.assertEqual(row["reason"], peer["reason"])
        self.assertEqual(row["syntax"], peer["syntax"])
        self.assertEqual(row["reason"]["value"], "SEQ_DECKSHUFFLE")
        bucket = result["reasons"]["DESTROY"]
        self.assertEqual(bucket["root_states"], dict(const=0, non_literal=2, missing=1))
        self.assertEqual(bucket["root_nodes"], {"BinOp": 1, "Name": 1})
        self.assertEqual(bucket["term_occurrences"]["REASON_COST"], 2)
        self.assertEqual(bucket["operator_occurrences"], {"+": 2, "|": 1})
        for r in env.rows:
            if not r["applicable"]:
                self.assertIsNone(r["reason"])
                self.assertIsNone(r["syntax"])

    def test_second_record_atomicity_and_success_statistics(self):
        cards = scripts()
        env = Env(self.root, cards)
        real, seen = reasons_run.record_facts, []

        def fail_second(doc, rec):
            if doc["source"]["path"] == "script/c1.lua":
                seen.append(rec["site"])
                if len(seen) == 2:
                    raise ValueError(f"second record {env.db}")
            return real(doc, rec)

        with patch.object(reasons_run, "record_facts", fail_second):
            code, _ = reasons_run.run_reasons(env.db, env.art)
        self.assertEqual(code, 1)
        self.assertEqual(len(seen), 2)
        rows = read_jsonl(env.art / ROW)
        self.assertTrue(rows)
        self.assertEqual({r["path"] for r in rows}, {"script/c2.lua"})
        cov = json.loads((env.art / COV).read_text(encoding="utf-8"))
        self.assertNotIn("DESTROY", cov["by_family"])
        self.assertNotIn("DESTROY", cov["reasons"])
        self.assertEqual(cov["unique_reason_pointers"], 3)
        self.assertEqual(cov["unique_term_pointers"], 3)
        self.assertEqual(cov["rows"], 6)
        self.assertEqual(cov["reasons"]["BANISH"]["operator_occurrences"], {"+": 1, "|": 0})
        self.assertEqual(cov["errors"], [{"path": "script/c1.lua",
            "error": "ValueError: second record <db>"}])

    def test_all_no_reason_calls_pass_identity_before_classification(self):
        from ..semantics import _records
        for replacement in ({"node": "Lit", "value": 1}, duel("Draw")):
            env = Env(self.root)
            doc = env.cards[1]
            for atom in ("SPECIAL_SUMMON", "SPECIAL_SUMMON_STEP", "SPECIAL_SUMMON_COMPLETE"):
                record = next(r for r in _records(doc) if r["atom_type"] == atom)
                with patch.object(reasons_run, "_records", return_value=[record]):
                    with patch("script_model.wire.actions.resolve", return_value=replacement):
                        self.assertEqual(reasons_run.run_reasons(env.db, env.art)[0], 1)
                self.assertEqual(read_jsonl(env.art / ROW), [])

    def test_pool_gate_zero_new_artifacts_and_determinism(self):
        env = Env(self.root)
        for name in (ROW, COV):
            self.assertEqual((env.art / name).read_bytes(), (env.repeat / name).read_bytes())
        target = self.root / "refused"
        self.assertEqual(reasons_run.run_reasons(env.db, target, "FORGED"),
                         (2, "build_zip_hash_mismatch"))
        self.assertFalse(target.exists())
        conn = sqlite3.connect(env.db)
        conn.execute("UPDATE meta SET value='0' WHERE key='build_complete'")
        conn.commit()
        conn.close()
        self.assertEqual(reasons_run.run_reasons(env.db, target)[0], 2)
        self.assertFalse(target.exists())

    def test_escaped_function_full_verifier(self):
        doc, _ = expression_card(binop(const("A"), const("A"), "|"),
                                  function="c1.op~1/~0")
        env = Env(self.root, [doc])
        self.assertEqual(env.verify()["applicable"], 1)

    def test_driver_opaque_missing_and_damage_without_exception_masking(self):
        from ..semantics import _records
        from .test_semantics_actions import lit
        for expr in (name("REASON_COST"), lit(0), lit(None),
                     binop(const("A"), lit(1)),
                     binop(const("A"), const("B"), "-")):
            doc, _ = expression_card(expr)
            _make_db(self.root / "source.sqlite3", [(doc["source"]["path"],
                "card", "complete", "a" * 64, json.dumps(doc))])
            self.assertEqual(reasons_run.run_reasons(self.root / "source.sqlite3",
                                                     self.root / "out")[0], 0)
            row = read_jsonl(self.root / "out" / ROW)[0]
            self.assertEqual(row["reason"]["lit"], "non_literal")
            self.assertEqual(row["syntax"]["form"], "opaque")
            self.assertEqual(row["syntax"]["terms"], [])
        for expr in (None, {"node": "ConstRef", "name": ""},
                     {"node": "BinOp", "op": "+", "lhs": const("A")}):
            # Freeze a genuine candidate before damaging its reason slot.
            doc, rec = expression_card(const("A"))
            records = _records(doc)
            doc["functions"]["c1.op"]["body"]["body"][0]["expr"]["args"][1] = expr
            _make_db(self.root / "source.sqlite3", [(doc["source"]["path"],
                "card", "complete", "a" * 64, json.dumps(doc))])
            with patch.object(reasons_run, "_records", return_value=records):
                self.assertEqual(reasons_run.run_reasons(self.root / "source.sqlite3",
                                                         self.root / "out")[0], 1)
            self.assertEqual(read_jsonl(self.root / "out" / ROW), [])
