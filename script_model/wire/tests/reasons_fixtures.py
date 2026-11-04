"""REASON fixtures: real producer and old exporter, independently built baseline."""
import contextlib
import io
import json
import sqlite3
import sys
from pathlib import Path

from .actions_fixtures import read_jsonl, write_jsonl
from .export_fixtures import _card, _make_db, _step
from .test_export_sem import _fn, _op
from .test_semantics_actions import const, duel, lit, name

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "docs/wire"))
import verify_semantics_reasons as verifier

ROW = "semantics-reasons.jsonl"
COV = "semantics-reasons-coverage.json"
METHODS = {"DESTROY": ("Destroy", 1), "DRAW": ("Draw", 2),
           "LP_DAMAGE": ("Damage", 2), "LP_RECOVER": ("Recover", 2),
           "SEARCH": ("SendtoHand", 2), "SEND_TO_HAND": ("SendtoHand", 2),
           "SEND_TO_GY": ("SendtoGrave", 1), "BANISH": ("Remove", 2),
           "SEND_TO_DECK": ("SendtoDeck", 3)}


def binop(left, right, op="+"):
    return {"node": "BinOp", "op": op, "lhs": left, "rhs": right}


def expression_card(expr, cid=1, function=None, atom="DESTROY", missing=False):
    method, index = METHODS[atom]
    args = [const(f"NEIGHBOR_{i}") for i in range(index + 2)]
    args[0] = name("g")
    args[index] = expr
    if missing:
        args = args[:index]
    call = duel(method, *args)
    function = function or f"c{cid}.op"
    doc = _card(cid, functions={function: _fn(_step(call), params=("tp",))},
                effects=[{"handlers": {"operation": "fn/" + function}}])
    site = "/functions/" + function.replace("~", "~0").replace("/", "~1")
    return doc, {"site": site + "/body/body/0/expr", "function": function,
                 "atom_type": atom}


def scripts():
    mix = binop(binop(const("REASON_COST"), const("REASON_COST")),
                binop(const("POS_FACEUP"), const("REASON_EFFECT"), "|"))
    first = _op(1, _step(duel("Destroy", name("g"), mix), span=5),
                _step(duel("Destroy", name("g")), span=6),
                _step(duel("Destroy", name("g"), name("REASON_COST")), span=7),
                _step(duel("Draw", name("tp"), lit(1), const("REASON_EFFECT")), span=8),
                _step(duel("Damage", name("tp"), lit(500), const("REASON_COST")), span=9),
                _step(duel("Recover", name("tp"), lit(500), const("POS_FACEUP")), span=10),
                _step(duel("SendtoHand", name("g"), lit(0),
                           const("SEQ_DECKSHUFFLE")), span=11))
    second = _op(2, _step(duel("SendtoGrave", name("g"), const("REASON_EFFECT")), span=5),
                 _step(duel("Remove", name("g"), const("POS_FACEUP"),
                            binop(const("REASON_COST"), const("REASON_EFFECT"))), span=6),
                 _step(duel("SendtoDeck", name("g"), lit(0), const("SEQ_DECKTOP"),
                            name("reason")), span=7),
                 _step(duel("SpecialSummon", name("c"), lit(0), name("tp"),
                            name("tp"), lit(False), lit(False), const("POS_FACEUP")), span=8),
                 _step(duel("SpecialSummonStep", name("c"), lit(0), name("tp"),
                            name("tp"), lit(False), lit(False), const("POS_FACEUP")), span=9),
                 _step(duel("SpecialSummonComplete"), span=10))
    return [first, second]


class Env:
    def __init__(self, root, cards=None):
        from ..export import run_export
        from ..reasons_run import run_reasons
        self.root = Path(root)
        self.db = self.root / "v2.sqlite3"
        self.art, self.repeat, self.v7 = (self.root / n for n in ("art", "repeat", "v7"))
        self.cards = cards if cards is not None else scripts()
        _make_db(self.db, [(s["source"]["path"], "card", "complete", "a" * 64,
                           json.dumps(s)) for s in self.cards])
        with contextlib.redirect_stdout(io.StringIO()):
            for out in (self.art, self.repeat):
                assert run_reasons(self.db, out) == (0, None)
            assert run_export(self.db, self.v7, sem=True) == (0, None)
        self.rows = read_jsonl(self.art / ROW)

    def verify(self):
        return verifier.verify_core(self.art, self.repeat, self.v7, self.db)

    def tamper_rows(self, mutate):
        for folder in (self.art, self.repeat):
            rows = read_jsonl(folder / ROW)
            mutate(rows)
            write_jsonl(folder / ROW, rows)

    def tamper_coverage(self, mutate):
        for folder in (self.art, self.repeat):
            cov = json.loads((folder / COV).read_text(encoding="utf-8"))
            mutate(cov)
            (folder / COV).write_text(json.dumps(cov) + "\n", encoding="utf-8")

    def tamper_v7(self, mutate):
        rows = read_jsonl(self.v7 / "atoms.jsonl")
        mutate(rows)
        write_jsonl(self.v7 / "atoms.jsonl", rows)

    def tamper_source(self, mutate):
        conn = sqlite3.connect(self.db)
        try:
            for path, blob in conn.execute("SELECT path,json FROM v2_script").fetchall():
                doc = json.loads(blob)
                mutate(doc)
                conn.execute("UPDATE v2_script SET json=? WHERE path=?", (json.dumps(doc), path))
            conn.commit()
        finally:
            conn.close()
