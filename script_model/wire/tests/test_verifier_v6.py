"""Verifier-self negatives: the v6 mirror and checkers must reject tampering.

镜像落后于生产判据、组核验断言缺失、记录比对声明化——三者都曾让全量
verifier 在被篡改产物上照常通过；这里逐项锁死。
"""
import json
import os
import sys
import unittest

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(_HERE, "..", "..", "docs", "wire")))

from verify_receiver_env_v6 import build_envs, value_class  # noqa: E402
from verify_summon_groups_v6 import check_groups  # noqa: E402
import verify_export_v6  # noqa: E402

from script_model.wire import receiver_provenance as rp, summon_groups
from script_model.wire.context import effect_refs
from script_model.wire.map import map_script
from script_model.wire.sites import classify, scan_sources

from .test_receiver_provenance import (call, handler_card, invoke, name, step)


def prepared(card_script):
    records = map_script(card_script)
    sites = scan_sources(card_script)
    _cls, _u, record_sites = classify(card_script, sites)
    for record in records:
        record.setdefault("sub_type", "")
        key = (record.get("function"), record.get("span"), record["atom_type"])
        paths = record_sites.get(key, [])
        record["site"] = paths.pop(0) if paths else None
    return records, sites


def grouped_fixture():
    """双 Step 单组合法场景（零 Invoke，组成立与快照无关）。"""
    script = handler_card([
        step(call("Duel", "SpecialSummonStep", name("g"), name("tp"))),
        step(call("Duel", "SpecialSummonStep", name("c"), name("tp"))),
        step(call("Duel", "SpecialSummonComplete"))])
    records, sites = prepared(script)
    groups = summon_groups.annotate_protocol(script, records, sites)
    return script, records, groups


class VerifierMirrorTests(unittest.TestCase):
    def test_mirror_degrades_shadowed_loop_variables(self):
        # P1：for _,g in ipairs(cfg) 遮蔽外层 native g——镜像须与生产同判
        body = [{"node": "ForInStep", "targets": ["_", "g"],
                 "iter_exprs": [call("ipairs", name("cfg"))],
                 "body": {"node": "Block",
                          "body": [step(invoke(name("g")))]}}]
        script = handler_card(body)
        ptr = "/functions/op/body/body/0/body/body/0"
        prod = rp.build_env(script, effect_refs(script))[ptr]
        mirror = build_envs(script, {"op"})[ptr]
        for env in (prod, mirror):
            self.assertEqual(value_class(invoke(name("g")), env), "unknown")


class VerifierRejectionTests(unittest.TestCase):
    def test_check_groups_accepts_then_rejects_region_inversion(self):
        # P1：regions 倒置必须被拒（生产按语句序追加，不重排）
        script, records, groups = grouped_fixture()
        snaps = build_envs(script, {"op"})
        path = script["source"]["path"]
        check_groups(script, path, records, groups, snaps)
        groups[0]["regions"] = list(reversed(groups[0]["regions"]))
        with self.assertRaises(AssertionError):
            check_groups(script, path, records, groups, snaps)

    def test_record_comparison_rejects_non_protocol_tamper(self):
        # P1：非协议字段（如 target）篡改必须被拒，协议字段变化放行
        old = [{"path": "p", "site": "s", "atom_type": "SPECIAL_SUMMON_STEP",
                "target": "g", "quantity": None,
                "protocol_status": "unresolved"}]
        self.assertEqual(verify_export_v6.assert_summon_records_stable(
            old, json.loads(json.dumps(old)), expected=1), 1)
        tampered = json.loads(json.dumps(old))
        tampered[0]["target"] = "REVIEW_TAMPERED_NON_PROTOCOL_VALUE"
        with self.assertRaises(AssertionError):
            verify_export_v6.assert_summon_records_stable(old, tampered,
                                                          expected=1)
        shifted = json.loads(json.dumps(old))
        shifted[0]["protocol_status"] = "source_group_candidate"
        self.assertEqual(verify_export_v6.assert_summon_records_stable(
            old, shifted, expected=1), 1)

    def test_stats_defaults_when_snapshots_passed_without_stats(self):
        # P2：传 snapshots 省略 stats 须就地零账，不得 KeyError（放行路径执行）
        script = handler_card([
            step(call("Duel", "SpecialSummonStep",
                      invoke(name("g"), "GetFirst"), name("tp"))),
            step(call("Duel", "SpecialSummonComplete"))])
        records, sites = prepared(script)
        snaps = build_envs(script, {"op"})
        groups = summon_groups.annotate_protocol(script, records, sites, snaps)
        self.assertEqual(len(groups), 1)


if __name__ == "__main__":
    unittest.main()
