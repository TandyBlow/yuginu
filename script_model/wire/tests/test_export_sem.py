# -*- coding: utf-8 -*-
"""S4 v7 语义装配单元：三键内嵌正例、身份联表负例。"""
import unittest
from unittest.mock import patch

from .export_fixtures import _card, _step

TP = {"node": "Name", "id": "tp"}


def _duel(method, *args):
    return {"node": "Call", "callee": {"node": "Field",
            "obj": {"node": "Name", "id": "Duel"}, "name": method},
            "args": list(args)}


def _fn(*steps, params=()):
    return {"params": list(params), "varargs": False,
            "body": {"node": "Block", "body": list(steps)}}


def _op(cid, *steps):
    """标准卡：functions 键与 effects handler 同名（c{cid}.op），带 tp 参数。"""
    return _card(cid, functions={f"c{cid}.op": _fn(*steps, params=("tp",))},
                 effects=[{"handlers": {"operation": f"fn/c{cid}.op"}}])


def _prep(script):
    """与 _export_row 同管线：map→site 分配→协议组。返回 (atoms, groups)。"""
    from ..context import effect_refs
    from ..map import map_script
    from ..receiver_provenance import build_env as receiver_env
    from ..sites import classify, scan_sources
    from ..summon_groups import annotate_protocol
    atoms = map_script(script)
    for a in atoms:
        a.setdefault("sub_type", "")
    sites = scan_sources(script)
    _cls, _un, record_sites = classify(script, sites)
    for a in atoms:
        key = (a.get("function"), a.get("span"), a["atom_type"])
        a["site"] = record_sites.get(key, []).pop(0)
    refs = effect_refs(script)
    snaps = receiver_env(script, refs) \
        if any(a.get("summon_phase") for a in atoms) else None
    return atoms, annotate_protocol(script, atoms, sites, snaps)


class EnrichTests(unittest.TestCase):
    def test_embeds_three_keys_mixed_origins(self):
        from ..export_sem import enrich
        script = _op(1, _step(_duel("SelectMatchingCard",
                                    {"node": "Name", "id": "op"}, TP,
                                    {"node": "Name", "id": "c"},
                                    {"node": "ConstRef",
                                     "name": "LOCATION_MZONE"},
                                    {"node": "Lit", "value": 0},
                                    {"node": "Lit", "value": 1})),
                     _step(_duel("Destroy", TP)),
                     _step(_duel("Damage", TP, {"node": "Lit", "value": 500},
                                 {"node": "ConstRef",
                                  "name": "REASON_EFFECT"})))
        atoms, groups = _prep(script)
        enrich(script, atoms, groups, script["source"]["path"])
        by = {a["atom_type"]: a for a in atoms}
        d = by["DESTROY"]
        for k in ("semantics", "targets", "guards"):  # 契约断言（非访问）
            self.assertIn(k, d)
        self.assertEqual(d["targets"]["origin"], "handler_param")
        self.assertEqual(d["semantics"]["effect_attribution"]["status"],
                         "attributed")
        self.assertEqual(d["guards"], [])
        self.assertEqual(by["LP_DAMAGE"]["targets"]["applicable"], False)
        self.assertEqual(d["targets"]["target_ptr"],
                         d["site"] + "/args/0")
        for banned in ("registrations", "path", "site", "atom_type",
                       "function"):
            self.assertNotIn(banned, d["semantics"])

    def test_same_site_two_atom_types(self):
        from ..export_sem import enrich
        script = _op(2, _step(_duel("SendtoHand",
                                    {"node": "Name", "id": "tp"},
                                    {"node": "ConstRef",
                                     "name": "REASON_EFFECT"})))
        atoms, groups = _prep(script)
        path = script["source"]["path"]
        try:
            enrich(script, atoms, groups, path)
        except ValueError as exc:  # 同 site 双族必须分别保留（S02 判据）
            self.fail(f"同 site 不同 atom_type 不得整卡拒绝: {exc}")
        self.assertEqual(len(atoms), 2)
        self.assertEqual(atoms[0]["site"], atoms[1]["site"])
        self.assertNotEqual(atoms[0]["targets"], atoms[1]["targets"],
                            "同 site 双族必须各自联表（禁止 site 级共享）")
        self.assertEqual({a["atom_type"] for a in atoms},
                         {"SEARCH", "SEND_TO_HAND"})
        self.assertEqual(atoms[0]["guards"], atoms[1]["guards"])

    def test_duplicate_key_red(self):
        from ..export_sem import enrich
        dup = {"path": "script/c9.lua", "site": "/x", "atom_type": "DESTROY",
               "function": "op"}
        with self.assertRaises(ValueError):
            enrich({"functions": {}}, [dup, dict(dup)], [], "script/c9.lua")

    def test_function_mismatch_red(self):
        from .. import export_sem
        script = _op(3, _step(_duel("Destroy", TP)))
        atoms, groups = _prep(script)
        real = export_sem.conclude

        def lying(ctx, record):
            row = real(ctx, record)
            row["function"] = "other"
            return row

        with patch.object(export_sem, "conclude", lying):
            with self.assertRaises(ValueError):
                export_sem.enrich(script, atoms, groups,
                                  script["source"]["path"])


