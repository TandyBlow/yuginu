"""Nine slots, exact symbolic traversal, opaque boundaries and damaged nodes."""
import unittest

from ..reasons import record_facts
from .reasons_fixtures import (METHODS, binop, const, duel, expression_card, lit, name,
                               verifier)


class ReasonFactsTests(unittest.TestCase):
    def facts(self, expression, **kwargs):
        script, record = expression_card(expression, **kwargs)
        row, kind = record_facts(script, record)
        why_reason, syntax, mirror_kind = verifier.facts(script, row)
        self.assertEqual((row["reason"], row["syntax"], kind),
                         (why_reason, syntax, mirror_kind))
        return row, kind

    def test_all_nine_slots_with_distinct_neighbors(self):
        for atom, (_method, slot) in METHODS.items():
            with self.subTest(atom=atom):
                row, kind = self.facts(const("STRANGE_CONSTANT"), atom=atom)
                self.assertEqual(row["reason"], {"value": "STRANGE_CONSTANT",
                    "ptr": row["site"] + f"/args/{slot}", "lit": "const"})
                self.assertEqual(kind, "ConstRef")
                self.assertEqual(row["syntax"]["terms"], [
                    {"name": "STRANGE_CONSTANT", "ptr": row["reason"]["ptr"]}])
                self.assertEqual(row["syntax"]["form"], "const")

    def test_root_states_missing_and_explicit_nil_zero(self):
        for expr in (lit(0), lit(None), lit("REASON_COST"), name("REASON_COST")):
            row, _ = self.facts(expr)
            self.assertEqual(row["reason"]["lit"], "non_literal")
            self.assertIsNone(row["reason"]["value"])
            self.assertIsNotNone(row["reason"]["ptr"])
            self.assertEqual(row["syntax"]["why"], "non_const_leaf")
        row, kind = self.facts(const("IGNORED"), missing=True)
        self.assertEqual(row["reason"], {"value": None, "ptr": None, "lit": "missing"})
        self.assertEqual(row["syntax"], {"form": "missing", "terms": [],
            "operators": [], "why": None, "opaque_at": None})
        self.assertIsNone(kind)

    def test_tree_orders_mixed_operators_and_repeated_terms(self):
        expr = binop(binop(const("REASON_COST"), const("REASON_COST")),
                     binop(const("POS_FACEUP"), const("SEQ_DECKSHUFFLE"), "|"))
        row, _ = self.facts(expr)
        ptr, syntax = row["reason"]["ptr"], row["syntax"]
        self.assertEqual(syntax["form"], "composition")
        self.assertEqual(row["reason"]["lit"], "non_literal")
        self.assertEqual(syntax["terms"], [{"name": n, "ptr": ptr + p} for n, p in
            (("REASON_COST", "/lhs/lhs"), ("REASON_COST", "/lhs/rhs"),
             ("POS_FACEUP", "/rhs/lhs"), ("SEQ_DECKSHUFFLE", "/rhs/rhs"))])
        self.assertEqual(syntax["operators"], [{"op": o, "ptr": ptr + p} for o, p in
            (("+", ""), ("+", "/lhs"), ("|", "/rhs"))])

    def test_deep_left_and_right_association(self):
        for side in ("left", "right"):
            expr = const("A")
            for i in range(50):
                expr = binop(expr, const(str(i))) if side == "left" else \
                    binop(const(str(i)), expr)
            row, _ = self.facts(expr)
            self.assertEqual(len(row["syntax"]["operators"]), 50)
            self.assertEqual(len(row["syntax"]["terms"]), 51)

    def test_opaque_first_preorder_blocker_clears_partial_terms(self):
        expr = binop(binop(const("A"), lit(1)), binop(name("B"), const("C"), "-"))
        row, _ = self.facts(expr)
        self.assertEqual(row["syntax"], {"form": "opaque", "terms": [],
            "operators": [], "why": "non_const_leaf",
            "opaque_at": row["reason"]["ptr"] + "/lhs/rhs"})

    def test_all_opaque_categories_and_no_helper_or_closure_expansion(self):
        cases = [(binop(const("A"), const("B"), op), "unsupported_operator")
                 for op in ("-", "*", "&")]
        cases += [(duel("Draw", const("A")), "call_or_invoke"),
                  ({"node": "Call", "callee": name("bit.bor"), "args": [const("A")]},
                   "call_or_invoke"),
                  ({"node": "Invoke", "obj": name("g"), "method": "f", "args": []},
                   "call_or_invoke"),
                  ({"node": "FuncLit", "body": {"broken": None}}, "closure"),
                  ({"node": "DynIndex", "obj": name("t"), "key": const("A")},
                   "non_const_leaf"),
                  ({"node": "Field", "obj": name("t"), "name": "A"}, "non_const_leaf"),
                  ({"node": "Paren", "expr": const("A")}, "unsupported_node")]
        for expr, why in cases:
            row, _ = self.facts(expr)
            self.assertEqual(row["syntax"]["why"], why)
            self.assertEqual(row["syntax"]["opaque_at"], row["reason"]["ptr"])
            self.assertEqual(row["syntax"]["terms"], [])

    def test_structural_damage_is_rejected_in_both_implementations(self):
        malformed = [None, 0, "REASON_COST", {}, {"node": ""},
                     {"node": "ConstRef"}, const(""), const(1),
                     {"node": "BinOp", "lhs": const("A"), "rhs": const("B")},
                     {"node": "BinOp", "op": "+", "lhs": const("A")},
                     binop(const("A"), None), binop(const("A"), const(""))]
        for expr in malformed:
            for root in (expr, binop(const("A"), expr)):
                script, record = expression_card(root)
                with self.subTest(expr=root):
                    with self.assertRaises(ValueError):
                        record_facts(script, record)
                    with self.assertRaises(AssertionError):
                        verifier.facts(script, record)

    def test_rfc6901_single_decode_and_invoke(self):
        for fn in ("c1.op~alias/1", "c1.op~1/~0", "c1.op/~~1"):
            row, _ = self.facts(const("A"), function=fn)
            self.assertEqual(row["reason"]["value"], "A")
        doc, record = expression_card(const("A"))
        call = doc["functions"]["c1.op"]["body"]["body"][0]["expr"]
        call.update(node="Invoke", obj=name("Duel"), method="Destroy")
        row, _ = record_facts(doc, record)
        self.assertEqual(row["reason"]["value"], "A")
