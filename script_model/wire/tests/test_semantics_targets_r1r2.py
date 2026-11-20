# -*- coding: utf-8 -*-
"""S2 首轮复核整改：R1 绑定边界/R2 证据生命周期/R4 原子隔离。"""
import contextlib
import io
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from .semantics_fixtures import card, effect, fndef, name, step
from .test_receiver_provenance import assign, call
from .test_semantics_targets import LIT0, LIT1, DECK, rows_of, sel

MZONE = {"node": "ConstRef", "name": "LOCATION_MZONE"}


def op_script(*body, params=("e", "tp")):
    return card({"s.op": fndef(*body, params=params)},
                effects=[effect({"operation": "fn/s.op"})])


def destroys(doc):
    return [r["_row"] for r in rows_of(doc) if r["atom_type"] == "DESTROY"]


class BindingBoundaryTests(unittest.TestCase):
    def test_b01_loop_variable_shadows(self):
        loop = {"node": "ForInStep", "targets": ["_", "g"],
                "iter_exprs": [{"node": "Call", "callee": name("ipairs"),
                                "args": [name("cfg")]}],
                "body": {"node": "Block",
                         "body": [step(call("Duel", "Destroy", name("g")))]}}
        row = destroys(op_script(assign(["g"], [sel(DECK)]), loop))[0]
        self.assertEqual(row["origin"], "unknown")
        self.assertEqual(row["unknown_reason"], "loop_variable")

    def test_b02_later_iteration_overwrites(self):
        loop = {"node": "WhileStep", "cond": name("condition"),
                "body": {"node": "Block", "body": [
                    step(call("Duel", "Destroy", name("g"))),
                    assign(["g"], [name("cfg")])]}}
        row = destroys(op_script(assign(["g"], [sel(DECK)]), loop))[0]
        self.assertEqual(row["origin"], "unknown")
        self.assertEqual(row["unknown_reason"], "loop_rebind")

    def test_b03_closure_parameter_shadows(self):
        closure = {"node": "FuncLit", "params": ["g"],
                   "body": {"node": "Block",
                            "body": [step(call("Duel", "Destroy",
                                               name("g")))]}}
        row = destroys(op_script(assign(["g"], [sel(DECK)]),
                                 assign(["f"], [closure])))[0]
        self.assertEqual(row["origin"], "unknown")
        self.assertEqual(row["unknown_reason"], "closure_parameter")

    def test_b04_closure_capture_write_invalidates(self):
        closure = {"node": "FuncLit", "params": [],
                   "body": {"node": "Block",
                            "body": [assign(["g"], [name("cfg")])]}}
        invoke_f = {"node": "Call", "callee": name("f"), "args": []}
        row = destroys(op_script(assign(["g"], [sel(DECK)]),
                                 assign(["f"], [closure]), step(invoke_f),
                                 step(call("Duel", "Destroy", name("g")))))[0]
        self.assertEqual(row["origin"], "unknown")
        self.assertEqual(row["unknown_reason"], "closure_write")

    def test_b05_shadowed_duel_namespace(self):
        row = destroys(op_script(assign(["g"], [sel(DECK)]),
                                 step(call("Duel", "Destroy", name("g"))),
                                 params=("e", "Duel")))[0]
        self.assertEqual(row["origin"], "unknown")
        self.assertEqual(row["unknown_reason"], "shadowed_namespace")
