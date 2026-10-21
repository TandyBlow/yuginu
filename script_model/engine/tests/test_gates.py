"""验收闸门加固的负例：分支须自证完成；pending 增量按位置拒收。"""
import unittest

from script_model.engine.runtime_report import (ALLOWED_FAILURES,
                                                ALLOWED_PENDING, failure_key,
                                                pending_key)
from script_model.engine.verify import wellformed


def good(name="s"):
    return {"errors": [], "events": [{"name": "scenario.begin", "args": [name]},
                                     {"name": "scenario.done", "args": [name]}],
            "states": [1, 2], "loaded": ["script/a.lua"], "responses_used": 0}


class TestWellformed(unittest.TestCase):
    def test_complete_result_passes(self):
        self.assertEqual(wellformed(good(), "s"), [])

    def test_worker_errors_only_is_rejected(self):
        # 缺口3负例：worker 只返回 {"errors": []} 不得判通过
        self.assertEqual(wellformed({"errors": []}, "s"), ["events"])

    def test_missing_done_marker_rejected(self):
        r = good()
        r["events"] = [e for e in r["events"] if e["name"] != "scenario.done"]
        self.assertEqual(wellformed(r, "s"), ["scenario_markers"])

    def test_missing_fields_rejected(self):
        for key, want in (("states", "states"), ("loaded", "loaded"),
                          ("responses_used", "responses_used")):
            r = good()
            del r[key]
            self.assertEqual(wellformed(r, "s"), [want])
        r = good()
        r["states"] = [1]
        self.assertEqual(wellformed(r, "s"), ["states"])

    def test_nonempty_errors_rejected(self):
        r = good()
        r["errors"] = ["boom"]
        self.assertEqual(wellformed(r, "s"), ["errors"])


class TestPendingAllowlist(unittest.TestCase):
    def test_declared_allowlist_matches_itself(self):
        got = sorted(pending_key({"kind": k, "path": p, "span": s,
                                  **({"method": m} if k == "native_action_pending"
                                     else {"helper": m} if m else {})})
                    for k, p, s, m in ALLOWED_PENDING)
        self.assertEqual(got, list(ALLOWED_PENDING))

    def test_extra_pending_rejected(self):
        got = [pending_key({"kind": "native_action_pending",
                            "path": "script/x.lua", "span": 9,
                            "method": "SetCode"})]
        self.assertNotEqual(sorted(got), list(ALLOWED_PENDING))

    def test_moved_position_rejected(self):
        got = [e for e in ALLOWED_PENDING if e[0] != "native_action_pending"]
        got.append(("native_action_pending", "script/c72705654.lua", 34, "SetCode"))
        self.assertNotEqual(sorted(got), list(ALLOWED_PENDING))

    def test_missing_allowlisted_pending_rejected(self):
        got = [e for e in ALLOWED_PENDING if e[2] != 33]
        self.assertNotEqual(sorted(got), list(ALLOWED_PENDING))

    def test_failure_allowlist_shape(self):
        self.assertEqual(ALLOWED_FAILURES, (("SetCode", 33),))
        self.assertEqual(failure_key({"note": "SetCode",
                                      "site": {"span": 33}}), ("SetCode", 33))
        self.assertNotEqual((failure_key({"note": "SetCode",
                                          "site": {"span": 34}}),),
                            list(ALLOWED_FAILURES))


if __name__ == "__main__":
    unittest.main()
