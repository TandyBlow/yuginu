# -*- coding: utf-8 -*-
"""S4 阶段失败分类：映射/扫描/enrich/enrich 后 gap，仅语义装配计语义账。"""
import importlib
import json
import os
import tempfile
import unittest
from unittest.mock import patch

from .export_fixtures import _make_db, _step
from .test_export_sem import TP, _duel, _op


class StageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = os.path.join(self.tmp.name, "v2.sqlite3")
        self.out = os.path.join(self.tmp.name, "out")

    def _json(self, name):
        p = os.path.join(self.out, name)
        with open(p, encoding="utf-8") as f:
            if name.endswith(".json"):
                return json.load(f)
            return [json.loads(line) for line in f]

    def test_stage_failures_classified(self):
        """映射/扫描/enrich/enrich 后 gap 四阶段：仅 enrich 计语义错误账。"""
        good = _op(20, _step(_duel("Destroy", TP)))
        bad = _op(21, _step(_duel("Destroy", TP)),
                  _step(_duel("SendtoHand", TP)))
        bad["unexplained_ids"] = ["u1"]
        stages = {"map": ("script_model.wire.export", "map_script"),
                  "scan": ("script_model.wire.export", "scan_sources"),
                  "enrich": ("script_model.wire.export_sem", "enrich"),
                  "post_gap": ("script_model.wire.export", "_gap")}
        for stage, (modname, attr) in stages.items():
            _make_db(self.db, [(s["source"]["path"], "card", "complete",
                                "a" * 64, json.dumps(s))
                               for s in (good, bad)])
            from ..export import DEFAULT_BUILD_ZIP_HASH, run_export
            module = importlib.import_module(modname)
            real = getattr(module, attr)

            def flaky(*args, _real=real, _stage=stage, **kw):
                hit = next((a for a in args if isinstance(a, dict)
                            and a.get("card_id") == 21), None)
                if _stage in ("map", "scan", "enrich") and hit is not None:
                    raise RuntimeError(f"injected_{_stage}")
                if _stage == "post_gap" and args[2:4] == (
                        "script/c21.lua", "unexplained_construct"):
                    raise RuntimeError(f"injected_{_stage}")
                return _real(*args, **kw)

            with patch.object(module, attr, flaky):
                code, _ = run_export(self.db, self.out,
                                     expect_zip=DEFAULT_BUILD_ZIP_HASH,
                                     sem=True)
            self.assertEqual(code, 1, stage)
            atoms = self._json("atoms.jsonl")
            self.assertEqual([a["path"] for a in atoms],
                             ["script/c20.lua"], stage)
            sm = self._json("coverage.json")["semantics_summary"]
            self.assertEqual(sm["semantic_error_cards"],
                             1 if stage == "enrich" else 0, stage)


if __name__ == "__main__":
    unittest.main()
