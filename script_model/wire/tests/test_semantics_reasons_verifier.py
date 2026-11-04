"""Verifier rejection tests mutate both copies so determinism cannot hide gaps."""
import sqlite3
import tempfile
import unittest
from pathlib import Path

from .reasons_fixtures import Env


class ReasonVerifierTests(unittest.TestCase):
    def env(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        return Env(Path(tmp.name))

    def reject_rows(self, mutate):
        env = self.env()
        env.verify()
        env.tamper_rows(mutate)
        with self.assertRaises((AssertionError, ValueError, KeyError, TypeError)):
            env.verify()

    def test_schema_and_key_domain(self):
        changes = [lambda rs: rs[0].update(extra=1),
                   lambda rs: rs[0].pop("reason"),
                   lambda rs: rs[0].update(applicable=1),
                   lambda rs: rs.append(rs[0].copy()),
                   lambda rs: rs.pop(), lambda rs: rs.reverse(),
                   lambda rs: rs[0].update(function="c999.op"),
                   lambda rs: rs[0]["reason"].update(extra=1),
                   lambda rs: rs[0]["syntax"].update(extra=1)]
        for mutate in changes:
            with self.subTest(mutate=mutate):
                self.reject_rows(mutate)

    def test_exact_tree_order_operator_names_and_subtree_pointers(self):
        changes = [lambda s: s["terms"].reverse(),
                   lambda s: s["operators"].reverse(),
                   lambda s: s["terms"].pop(),
                   lambda s: s["operators"][0].update(op="|"),
                   lambda s: s["terms"][0].update(name="REASON_EFFECT"),
                   lambda s: s["terms"][0].update(ptr="/functions/c2.op/body/body/0/expr/args/1"),
                   lambda s: s["operators"][0].update(ptr=s["operators"][1]["ptr"])]
        for mutate in changes:
            def change(rows):
                mutate(next(r["syntax"] for r in rows if r["syntax"]
                            and r["syntax"]["form"] == "composition"))
            with self.subTest(mutate=mutate):
                self.reject_rows(change)

    def test_opaque_missing_and_inapplicable_contracts(self):
        def opaque(rows):
            return next(r for r in rows if r["syntax"] and r["syntax"]["form"] == "opaque")

        def missing(rows):
            return next(r for r in rows if r["syntax"] and r["syntax"]["form"] == "missing")

        changes = [lambda rs: opaque(rs)["syntax"].update(why="closure"),
                   lambda rs: opaque(rs)["syntax"].update(opaque_at=rs[0]["reason"]["ptr"]),
                   lambda rs: opaque(rs)["syntax"]["terms"].append({"name": "A", "ptr": "/fake"}),
                   lambda rs: missing(rs)["reason"].update(ptr="/fake"),
                   lambda rs: rs.remove(opaque(rs)),
                   lambda rs: rs.remove(missing(rs)),
                   lambda rs: next(r for r in rs if not r["applicable"]).update(reason={}),
                   lambda rs: rs[0]["reason"].update(value="REASON_COST")]
        for mutate in changes:
            with self.subTest(mutate=mutate):
                self.reject_rows(mutate)

    def test_coverage_metadata_and_all_counters(self):
        for field, value in (("schema_version", True), ("schema_version", 2),
                             ("build_zip_hash", "FORGED"), ("input_rows", 999),
                             ("rows", 1), ("unique_reason_pointers", 0),
                             ("unique_term_pointers", 0), ("errors", [{"bad": 1}])):
            env = self.env()
            env.tamper_coverage(lambda c: c.update({field: value}))
            with self.assertRaises(AssertionError):
                env.verify()
        for mutate in (lambda c: c["key_check"].update(applicable=0),
                       lambda c: c["by_family"].update(DESTROY=0),
                       lambda c: c["reasons"]["DESTROY"]["root_states"].update(missing=0),
                       lambda c: c["reasons"]["DESTROY"]["syntax_forms"].pop("const"),
                       lambda c: c["reasons"]["DESTROY"]["root_nodes"].update(MISSING=1),
                       lambda c: c["reasons"]["DESTROY"]["term_occurrences"].update(REASON_COST=1),
                       lambda c: c["reasons"]["DESTROY"]["operator_occurrences"].update({"|": 0}),
                       lambda c: c["reasons"]["DESTROY"]["opaque_why"].clear()):
            env = self.env()
            env.tamper_coverage(mutate)
            with self.assertRaises(AssertionError):
                env.verify()

    def test_baseline_duplicates_missing_field_and_source_requests(self):
        for mutate in (lambda rs: rs.append(rs[0].copy()),
                       lambda rs: next(r for r in rs if "reason_expr" in r).pop("reason_expr")):
            env = self.env()
            env.tamper_v7(mutate)
            with self.assertRaises(AssertionError):
                env.verify()
        for sql in ("DELETE FROM v2_script WHERE path='script/c1.lua'",
                    "UPDATE meta SET value='0' WHERE key='build_complete'"):
            env = self.env()
            conn = sqlite3.connect(env.db)
            conn.execute(sql)
            conn.commit()
            conn.close()
            with self.assertRaises(AssertionError):
                env.verify()

    def test_source_damage_and_no_dimension_identity_are_rejected(self):
        from verify_actions_mirror import resolve
        for replacement in ({"node": "Lit", "value": 1},
                            {"node": "Call", "callee": {"node": "Field", "name": "Draw",
                             "obj": {"node": "Name", "id": "Duel"}}, "args": []}):
            env = self.env()
            target = next(r for r in env.rows if not r["applicable"])

            def mutate(doc):
                if doc["source"]["path"] == target["path"]:
                    node = resolve(doc, target["site"])
                    node.clear()
                    node.update(replacement)

            env.tamper_source(mutate)
            with self.assertRaises((AssertionError, ValueError)):
                env.verify()
