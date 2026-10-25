# -*- coding: utf-8 -*-
"""S1 六轮收口回归：B2 表达式遍历/B3 绑定冻结/B4 多见证聚合/
B1 行级事实（direct 仅 handlers、no_entry 有据、site 词法身份）。"""
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

from .semantics_fixtures import (card, destroy_step, effect, field, fndef,
                                 inv, name, rows_by_function, step)
from .test_receiver_provenance import assign, call, reassign

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "docs" / "wire"))
from verify_semantics_proofs import validate_lib_context  # noqa: E402
from verify_semantics_v1 import check_against_v2  # noqa: E402

GETID = {"node": "Call", "callee": {"node": "Name", "id": "GetID"}, "args": []}


def _check(script, row):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        db = Path(td) / "x.sqlite3"
        conn = sqlite3.connect(db)
        conn.execute("create table v2_script(path text,json text)")
        conn.execute("insert into v2_script values (?,?)",
                     (script["source"]["path"], json.dumps(script)))
        conn.commit()
        conn.close()
        check_against_v2([row], db)


def _row(script, fn="s.destroy"):
    return rows_by_function(script)[fn][0]


class ExpressionPathTests(unittest.TestCase):
    def test_callee_object_inner_call_kept_outer_unresolved(self):
        outer = {"node": "Call", "callee": {"node": "Field",
                 "obj": call("s", "destroy"), "name": "callback"}, "args": []}
        script = card({"s.op": fndef(step(outer)),
                       "s.destroy": fndef(destroy_step())},
                      effects=[effect({"operation": "fn/s.op"})])
        row = _row(script)
        self.assertEqual(row["effect_attribution"]["status"], "attributed")
        self.assertFalse(row["effect_attribution"]["resolution_complete"])
        self.assertEqual(row["effect_attribution"]["entries"][0]["evidence"],
                         ["/functions/s.op/body/body/0/expr/callee/obj/callee"])

    def test_parameter_callee_clears_completeness(self):
        script = card({"s.op": fndef(
            step({"node": "Call", "callee": name("callback"), "args": []}),
            destroy_step(), params=("e", "callback"))},
            effects=[effect({"operation": "fn/s.op"})])
        row = _row(script, "s.op")
        self.assertEqual(row["effect_attribution"]["status"], "attributed")
        self.assertFalse(row["effect_attribution"]["resolution_complete"])


class BindingFreezeTests(unittest.TestCase):
    def test_mixed_targets_freeze_lhs_addresses(self):
        script = card({"s.op": fndef(
            reassign(["s", field("s", "destroy")],
                     [name("cfg"), name("other")]),
            reassign(["s"], [GETID]), step(call("s", "destroy"))),
            "s.destroy": fndef(destroy_step())},
            effects=[effect({"operation": "fn/s.op"})])
        self.assertEqual(_row(script)["effect_attribution"]["status"],
                         "unattributed")

    def test_shadowed_getid_param_is_not_factory(self):
        script = card({
            "s.op": fndef(step(call("s", "worker", field("s", "factory")))),
            "s.worker": fndef(assign(["s"], [GETID]),
                              step(call("s", "destroy")), params=("GetID",)),
            "s.factory": fndef({"node": "ReturnStep",
                                "values": [name("cfg")]}),
            "s.destroy": fndef(destroy_step())},
            effects=[effect({"operation": "fn/s.op"})])
        self.assertEqual(_row(script)["effect_attribution"]["status"],
                         "unattributed")

    def _shadowed_aux_scripts(self):
        card_script = card({"s.op": fndef(
            reassign(["aux"], [name("cfg")]),
            step(call("aux", "EnableBESRemove", name("c"))))})
        lib_script = card(
            {"Auxiliary.EnableBESRemove": fndef(step(inv(
                name("e1"), "SetOperation",
                field("Auxiliary", "RemoveOperation")))),
             "Auxiliary.RemoveOperation": fndef(destroy_step())},
            kind="lib", path="script/utility.lua", top_body={"node": "Block",
            "body": [reassign(["Auxiliary"],
                              [{"node": "TableLit", "entries": []}])]})
        return card_script, lib_script

    def test_shadowed_aux_root_emits_no_aux_call(self):
        from script_model.wire.attribution import build_context
        card_script, _lib = self._shadowed_aux_scripts()
        ctx = build_context(card_script)
        self.assertEqual([e for e in ctx["edges"]
                          if e["mechanism"] == "aux_call"], [])

    def test_forged_lib_context_with_shadowed_aux_rejected(self):
        card_script, lib_script = self._shadowed_aux_scripts()
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
            db = Path(td) / "x.sqlite3"
            conn = sqlite3.connect(db)
            conn.execute("create table v2_script(path text,json text)")
            conn.execute("insert into v2_script values (?,?)",
                         (card_script["source"]["path"],
                          json.dumps(card_script)))
            conn.commit()
            conn.close()

            def load(p):
                hit = sqlite3.connect(db).execute(
                    "SELECT json FROM v2_script WHERE path=?", (p,)).fetchone()
                return json.loads(hit[0]) if hit else None

            reg = {"src": card_script["source"]["path"] + "#s.op",
                   "consumer": "aux.EnableBESRemove",
                   "ptr": "/functions/s.op/body/body/1/expr/callee"}
            with self.assertRaises(AssertionError):
                validate_lib_context(lib_script, reg,
                                     "Auxiliary.RemoveOperation", load)


class MultiWitnessTests(unittest.TestCase):
    def test_two_paths_keep_single_entry_and_valid_chain(self):
        script = card({
            "s.op": fndef(step(call("s", "destroy"))),
            "s.target": fndef(step(inv(name("e"), "SetOperation",
                                       field("s", "middle"))), params=("e",)),
            "s.middle": fndef(step(call("s", "destroy"))),
            "s.destroy": fndef(destroy_step())},
            effects=[effect({"operation": "fn/s.op", "target": "fn/s.target"})])
        row = _row(script)
        entries = row["effect_attribution"]["entries"]
        self.assertEqual(len(entries), 1)
        self.assertEqual(len(entries[0]["evidence"]), 1)  # 不拼接成断链
        self.assertEqual(row["phase"]["value"], "operation")
        _check(script, row)  # verifier 放行真实行

    def _candidate_script(self, same_effect):
        factory = call("aux", "AddRitualProcGreater2", name("c"),
                       field("s", "filter"),
                       {"node": "ConstRef", "name": "LOCATION_HAND"},
                       {"node": "Lit", "value": None},
                       {"node": "Lit", "value": None},
                       {"node": "Lit", "value": True}, field("s", "destroy"))
        statement = {"node": "LocalAssign", "span": 5,
                     "targets": [name("e1")], "values": [factory]}
        effects = [effect({"operation": "fn/s.destroy"}, span=5,
                          creation=factory)] if same_effect else [
            effect({"operation": "fn/s.destroy"}),
            effect({}, span=5, creation=factory)]
        return card({"s.init": fndef(statement),
                     "s.filter": fndef({"node": "ReturnStep",
                                        "values": [{"node": "Lit",
                                                    "value": True}]}),
                     "s.destroy": fndef(destroy_step())}, effects=effects)

    def test_same_effect_candidate_and_direct_coexist(self):
        script = self._candidate_script(True)
        row = _row(script)
        entries = row["effect_attribution"]["entries"]
        self.assertEqual({e["effect_index"] for e in entries}, {0})
        self.assertEqual({m for e in entries for m in e["mechanisms"]},
                         {"direct", "aux_factory"})
        self.assertIsNone(row["phase"]["value"])  # 未声明候选：主阶段未知
        self.assertEqual(row["phase"]["roles"], ["operation"])  # 解释信息保留
        _check(script, row)

    def test_undeclared_candidate_keeps_phase_unknown(self):
        script = self._candidate_script(False)
        row = _row(script)
        self.assertEqual({e["effect_index"]
                          for e in row["effect_attribution"]["entries"]},
                         {0, 1})
        self.assertIsNone(row["phase"]["value"])
        _check(script, row)


class RowFactProducerGuardTests(unittest.TestCase):
    def test_genuine_rows_still_pass_full_check(self):
        # 正控制：真实 direct/注册/两跳链行过行级事实核验（V04-V06 修复
        # 不得误伤正常行；完整行 fact 核验见 test_semantics_row_facts）
        script = card({"s.op": fndef(step(call("s", "repop"))),
                       "s.repop": fndef(destroy_step())},
                      effects=[effect({"operation": "fn/s.op"})])
        _check(script, _row(script, "s.repop"))


if __name__ == "__main__":
    unittest.main()
