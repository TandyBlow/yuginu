# -*- coding: utf-8 -*-
"""step-3 核验器夹具：小库→生产产物双份→由产物派生 v7 基准。

仅供核验器自身回归（test_semantics_actions_verifier*）使用；产物派生
基准只复用产物行身份与 ptr，不复用镜像判据。篡改接口同时改写双份产物
（越过双跑闸），使每条契约规则必须靠自身判据拒收。
"""
import contextlib
import io
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[2] / "docs" / "wire"))
import verify_actions_contract as C  # noqa: E402

from .export_fixtures import _card, _make_db, _step  # noqa: E402
from .test_export_sem import _fn, _op  # noqa: E402
from .test_semantics_actions import (  # noqa: E402
    const, duel, lit, name)

ROW = "semantics-actions.jsonl"
COV = "semantics-actions-coverage.json"


def read_jsonl(path):
    return [json.loads(line) for line in
            Path(path).read_text(encoding="utf-8").splitlines()]


def write_jsonl(path, rows):
    Path(path).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n"
                                  for r in rows), encoding="utf-8")


def scripts(extra=()):
    """两张卡：三态齐备的 BANISH/SEND_TO_DECK + 无维族 DESTROY +
    双维 SPECIAL_SUMMON（槽位相邻放不同常量）；extra 供专项夹具追加。"""
    first = _op(1, _step(duel("Remove", name("g"), const("POS_FACEUP")),
                         span=5),
                _step(duel("Remove", name("g"), lit(1)), span=6),
                _step(duel("Remove", name("g")), span=7),
                _step(duel("SendtoDeck", name("g"), name("tp"),
                           const("SEQ_DECKTOP"), const("REASON_EFFECT")),
                      span=8))
    second = _op(2, _step(duel("Destroy", name("g")), span=5),
                 _step(duel("SpecialSummon", name("c"),
                            const("SUMMON_TYPE_XYZ"), name("tp"),
                            name("tc"), lit(False), lit(False),
                            const("POS_FACEDOWN_DEFENSE"),
                            const("POS_FACEUP")), span=6))
    return [first, second, *extra]


def escaped_function_card():
    """合法 RFC6901 转义函数键：function=c908.op~alias/1，
    site=/functions/c908.op~0alias~11/...（~ → ~0、/ → ~1）。"""
    key = "c908.op~alias/1"
    return _card(908,
                 functions={key: _fn(_step(duel("Remove", name("g"),
                                                const("POS_FACEUP"))),
                                     params=("tp",))},
                 effects=[{"handlers": {"operation": "fn/" + key}}])


class Env:
    def __init__(self, root, extra=()):
        from script_model.wire.actions_run import run_actions
        from script_model.wire.gate import DEFAULT_BUILD_ZIP_HASH
        self.root = Path(root)
        self.db = self.root / "v2.sqlite3"
        _make_db(self.db, [(s["source"]["path"], "card", "complete",
                            "a" * 64, json.dumps(s))
                           for s in scripts(extra)])
        self.art, self.repeat = self.root / "art", self.root / "repeat"
        self.v7 = self.root / "v7"
        with contextlib.redirect_stdout(io.StringIO()):
            for out in (self.art, self.repeat):
                code, _ = run_actions(self.db, out,
                                      expect_zip=DEFAULT_BUILD_ZIP_HASH)
                assert code == 0, "夹具生产失败"
        self.rows = read_jsonl(self.art / ROW)
        self.v7.mkdir()
        baseline = []
        for row in self.rows:
            base = {k: row[k] for k in ("path", "site", "atom_type",
                                        "function")}
            for name, expr in C.EXPRS.get(row["atom_type"], {}).items():
                base[expr] = row["dimensions"][name]["ptr"]
            baseline.append(base)
        write_jsonl(self.v7 / "atoms.jsonl", baseline)

    def verify(self):
        import verify_semantics_actions as verifier
        return verifier.verify_core(self.art, self.repeat, self.v7, self.db)

    def _both(self, name, mutate):
        for folder in (self.art, self.repeat):
            path = folder / name
            rows = read_jsonl(path)
            mutate(rows)
            write_jsonl(path, rows)

    def tamper_rows(self, mutate):
        self._both(ROW, mutate)

    def tamper_coverage(self, mutate):
        for folder in (self.art, self.repeat):
            path = folder / COV
            cov = json.loads(path.read_text(encoding="utf-8"))
            mutate(cov)
            path.write_text(json.dumps(cov, ensure_ascii=False, indent=1)
                            + "\n", encoding="utf-8")

    def tamper_v7(self, mutate):
        path = self.v7 / "atoms.jsonl"
        rows = read_jsonl(path)
        mutate(rows)
        write_jsonl(path, rows)
