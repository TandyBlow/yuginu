"""V2 movement fixtures; argument trees and exports remain independently inspectable."""
import json
import pathlib
import tempfile
import unittest

from .export_fixtures import _card, _make_db, _step, resolve_pointer


def name(symbol):
    return {"node": "Name", "id": symbol}


def const(symbol):
    return {"node": "ConstRef", "name": symbol}


def call(method, *args, form="Call"):
    node = {"node": form, "args": list(args)}
    if form == "Invoke":
        node.update(obj=name("Duel"), method=method)
    else:
        node["callee"] = {"node": "Field", "obj": name("Duel"), "name": method}
    return node


def function(*steps):
    return {"body": {"node": "Block", "body": list(steps)}}


class MovementFixture(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = pathlib.Path(self.tmp.name) / "v2.sqlite3"
        self.out = pathlib.Path(self.tmp.name) / "out"

    def export(self, *scripts):
        from ..export import run_export
        rows = [(s["source"]["path"], s["kind"], s["status"],
                 s["source"]["sha256"], json.dumps(s)) for s in scripts]
        _make_db(str(self.db), rows)
        self.assertEqual(run_export(str(self.db), str(self.out)), (0, None))
        self.atoms = [json.loads(s) for s in
                      (self.out / "atoms.jsonl").read_text(encoding="utf-8").splitlines()]
        self.gaps = [json.loads(s) for s in
                     (self.out / "gaps.jsonl").read_text(encoding="utf-8").splitlines()]
        self.coverage = json.loads((self.out / "coverage.json").read_text(encoding="utf-8"))
        self.assertEqual(sum(r["n_atoms"] for r in self.coverage["per_card"]),
                         len(self.atoms))
        self.assertEqual(sum(r["n_gaps"] for r in self.coverage["per_card"]),
                         len(self.gaps))

    def assert_arguments(self, script, atom):
        source = resolve_pointer(script, atom["site"])
        self.assertEqual(source["node"], "Call")
        slots = {"target_expr": 0, "reason_expr": 1}
        if atom["atom_type"] == "BANISH":
            slots.update(pos_expr=1, reason_expr=2)
        for field, idx in slots.items():
            if idx < len(source["args"]):
                self.assertEqual(resolve_pointer(script, atom[field]), source["args"][idx])
            else:
                self.assertIsNone(atom[field])
