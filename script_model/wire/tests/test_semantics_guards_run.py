# -*- coding: utf-8 -*-
"""S3 守卫驱动：CLI→run_guards 输入接线负例、R4 卡内中途原子隔离、
请求 path 完整性、verifier 回查集完整性、双跑确定性。"""
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from script_model.wire import guards_run
from script_model.wire.guards_run import run_guards

from .test_semantics_guards import COND, P, guard, ifx
from .test_receiver_provenance import call, fn, name, step

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "docs" / "wire"))
from verify_semantics_guards import replay  # noqa: E402

class DriverTests(unittest.TestCase):
    def _build(self, cards, target_rows, coverage):
        td = tempfile.mkdtemp()
        db = Path(td) / "v2.sqlite3"
        conn = sqlite3.connect(db)
        conn.execute("create table meta(key text, value text)")
        conn.execute("insert into meta values ('build_complete','1')")
        conn.execute("insert into meta values ('build_zip_hash','z')")
        conn.execute("create table v2_script(path text, kind text, "
                     "status text, sha256 text, json text)")
        for p, s in cards:
            conn.execute("insert into v2_script values (?,?,?,?,?)",
                         (p, "card", "ok", "a" * 64,
                          s if isinstance(s, str) else json.dumps(s)))
        conn.commit()
        conn.close()
        tp = Path(td) / "t.jsonl"
        tp.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n"
                              for r in target_rows), encoding="utf-8")
        vp = Path(td) / "v.json"
        vp.write_text(json.dumps(coverage), encoding="utf-8")
        return str(db), tp, vp, Path(td)

    def test_wiring_and_isolation(self):
        script = {"source": {"path": "script/c1.lua"}, "card_id": 1,
                  "kind": "card", "functions": {"f": fn(
                      ifx((COND, [step(call("Duel", "Destroy",
                                            name("g")))])))},
                  "top_body": {}, "effects": []}
        site = P + "/0/branches/0/body/body/0/expr"
        reg = P + "/0"
        rows = [{"path": "script/c1.lua", "site": site, "atom_type":
                 "DESTROY", "witnesses": [P + "/0/branches/0/cond"],
                 "derivations": []}]
        cov = {"special_summon_protocol": {"groups": [
            {"path": "script/c1.lua", "regions": [
                {"site": reg, "flags": {"conditional": True,
                                        "looped": False}}],
             "conditional": True, "looped": False}]}}
        db, tp, vp, td = self._build(
            [("script/c1.lua", script), ("script/c2.lua", "[]")],
            rows, cov)
        out1 = td / "o1"
        code, reason = run_guards(db, str(out1), str(tp), str(vp),
                                  expect_zip="z")
        self.assertEqual(code, 1)
        self.assertEqual([e["path"] for e in
                          json.loads((out1 / "semantics-guards-coverage.json")
                                     .read_text(encoding="utf-8"))
                          ["errors"]], ["script/c2.lua"])
        got = [json.loads(l) for l in
               (out1 / "semantics-guards.jsonl")
               .read_text(encoding="utf-8").splitlines()]
        self.assertEqual([r["ptr"] for r in got],
                         [P + "/0", site, P + "/0/branches/0/cond"])
        self.assertEqual(got[0]["families"], ["protocol_region"])
        self.assertEqual(got[1]["families"], ["site"])
        self.assertEqual(got[2]["families"], ["witness"])
        self.assertEqual(got[2]["guards"], [])
        out2 = td / "o2"
        run_guards(db, str(out2), str(tp), str(vp), expect_zip="z")
        self.assertEqual((out1 / "semantics-guards.jsonl").read_bytes(),
                         (out2 / "semantics-guards.jsonl").read_bytes())

    def test_wiring_refusals(self):
        db, tp, vp, td = self._build([("script/c1.lua", {"functions": {}})],
                                     [], {})
        code, reason = run_guards(db, str(td / "o3"), str(tp),
                                  str(td / "nofile.json"), expect_zip="z")
        self.assertEqual((code, reason), (2, "frozen_input_missing"))
        code, reason = run_guards(db, str(td / "o4"), str(tp), str(vp),
                                  expect_zip="z")
        self.assertEqual(code, 2)
        self.assertTrue(str(reason).startswith("frozen_input_invalid"))

    def _two_cards(self):
        """c1 双动作、c2 单动作；各自 site 行（与复核 D01 夹具同形）。"""
        scripts, rows = [], []
        for cid, n in ((1, 2), (2, 1)):
            path = f"script/c{cid}.lua"
            scripts.append((path, {"source": {"path": path},
                                   "card_id": cid, "kind": "card",
                                   "functions": {"f": fn(*[
                                       step(call("Duel", "Destroy",
                                                 name("g")))
                                       for _ in range(n)])},
                                   "top_body": {}, "effects": []}))
            rows.extend({"path": path, "site": f"{P}/{i}/expr",
                         "atom_type": "DESTROY", "witnesses": [],
                         "derivations": []} for i in range(n))
        return self._build(scripts, rows,
                           {"special_summon_protocol": {"groups": []}})

    @staticmethod
    def _rows(out):
        return [json.loads(l) for l in
                (Path(out) / "semantics-guards.jsonl")
                .read_text(encoding="utf-8").splitlines()]

    def test_atomic_injected_second_pointer(self):
        """D01：第二指针注入失败 → 坏卡零行，健康卡继续（生成器实现必漏）。"""
        db, tp, vp, td = self._two_cards()
        real, seen = guards_run.chain, []

        def fail_second(script, ptr):
            seen.append(ptr)
            if len(seen) == 2:
                raise RuntimeError("injected_second_pointer_failure")
            return real(script, ptr)

        with patch.object(guards_run, "chain", fail_second):
            code, _ = run_guards(db, str(Path(td) / "o"), str(tp), str(vp),
                                 expect_zip="z")
        self.assertEqual(code, 1)
        got = self._rows(Path(td) / "o")
        counts = {p: sum(r["path"] == p for r in got)
                  for p in ("script/c1.lua", "script/c2.lua")}
        self.assertEqual(counts, {"script/c1.lua": 0, "script/c2.lua": 1})

    def test_atomic_natural_late_pointer(self):
        """D02：卡内排序靠后的不可解析 witness 指针 → 该卡零行。"""
        db, tp, vp, td = self._two_cards()
        rows = [json.loads(l) for l in
                tp.read_text(encoding="utf-8").splitlines()]
        rows[0]["witnesses"] = ["/zz_invalid_pointer"]
        tp.write_text("".join(json.dumps(r) + "\n" for r in rows),
                      encoding="utf-8")
        code, _ = run_guards(db, str(Path(td) / "o"), str(tp), str(vp),
                             expect_zip="z")
        self.assertEqual(code, 1)
        got = self._rows(Path(td) / "o")
        counts = {p: sum(r["path"] == p for r in got)
                  for p in ("script/c1.lua", "script/c2.lua")}
        self.assertEqual(counts, {"script/c1.lua": 0, "script/c2.lua": 1})

    def test_missing_request_path_refused(self):
        """D03：冻结输入含 DB 不存在的请求 path → 拒收，不静默成功。"""
        db, tp, vp, td = self._two_cards()
        ghost = {"path": "script/NO_SUCH_CARD.lua",
                 "site": P + "/0/expr", "atom_type": "DESTROY"}
        with open(tp, "a", encoding="utf-8") as f:
            f.write(json.dumps(ghost) + "\n")
        code, reason = run_guards(db, str(Path(td) / "o"), str(tp),
                                  str(vp), expect_zip="z")
        self.assertEqual(code, 2)
        self.assertTrue(str(reason).startswith(
            "request_paths_missing_from_db"), reason)

    def test_verifier_replay_missing_db_card_red(self):
        """V01：DB 缺请求卡 → replay 红灯（回查集≠请求集）；完整 DB 通过。"""
        db, tp, vp, td = self._two_cards()
        out = Path(td) / "o"
        run_guards(db, str(out), str(tp), str(vp), expect_zip="z")
        rows = self._rows(out)
        targets = [json.loads(l) for l in
                   tp.read_text(encoding="utf-8").splitlines()]
        v6 = {"special_summon_protocol": {"groups": []}}
        full, _lit, _g, _p = replay(rows, targets, v6, db)
        self.assertEqual(len(full), 3)
        doctored = Path(td) / "doctored.sqlite3"
        src = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        dst = sqlite3.connect(doctored)
        src.backup(dst)
        src.close()
        dst.execute("delete from v2_script where path='script/c2.lua'")
        dst.commit()
        dst.close()
        with self.assertRaises(AssertionError) as cm:
            replay(rows, targets, v6, doctored)
        self.assertIn("源库缺卡", str(cm.exception))


if __name__ == "__main__":
    unittest.main()
