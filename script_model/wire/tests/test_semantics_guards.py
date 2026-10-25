# -*- coding: utf-8 -*-
"""S3 分支守卫：链推导正例/边界、四族收集、region 双侧承重夹具。"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "docs" / "wire"))
from verify_guards_mirror import region_flags  # noqa: E402

from script_model.wire.guards import chain, collect  # noqa: E402

from .test_receiver_provenance import (  # noqa: E402
    call, fn, funclit, name, step, while_step)

LITT = {"node": "Lit", "value": True}
LITF = {"node": "Lit", "value": False}
COND = call("Duel", "GetFirstTarget")
P = "/functions/f/body/body"


def ifx(*branches, orelse=None):
    node = {"node": "IfStep", "branches": [
        {"cond": c, "body": {"node": "Block", "body": list(b)}}
        for c, b in branches]}
    if orelse is not None:
        node["orelse"] = {"node": "Block", "body": list(orelse)}
    return node


def sc(*body):
    return {"functions": {"f": fn(*body)}}


def guard(ptr, **kw):
    return {"kind": "if", "step": ptr, "phase": "body", "taken": [],
            "negated": [], **kw}


class ChainTests(unittest.TestCase):
    def test_flat_and_do_and_first_cond(self):
        s = sc(step(call("Duel", "Destroy", name("g"))),
               {"node": "DoStep", "body": {"node": "Block", "body": [
                   step(call("Duel", "Destroy", name("g")))]}})
        self.assertEqual(chain(s, P + "/0/expr"), [])
        self.assertEqual(chain(s, P + "/1/body/body/0/expr"), [])

    def test_then_elseif_orelse(self):
        s = sc(ifx((LITF, [step(call("Duel", "Destroy", name("g")))]),
                   (LITT, [step(call("Duel", "Destroy", name("g")))]),
                   orelse=[step(call("Duel", "Destroy", name("g")))]))
        c0, c1 = P + "/0/branches/0/cond", P + "/0/branches/1/cond"
        self.assertEqual(chain(s, P + "/0/branches/0/body/body/0/expr"),
                         [guard(P + "/0", branch=0, taken=[
                             {"ptr": c0, "lit": "false"}])])
        self.assertEqual(chain(s, P + "/0/branches/1/body/body/0/expr"),
                         [guard(P + "/0", branch=1, taken=[
                             {"ptr": c1, "lit": "true"}],
                             negated=[{"ptr": c0, "lit": "false"}])])
        self.assertEqual(chain(s, P + "/0/orelse/body/0/expr"),
                         [guard(P + "/0", branch="orelse", negated=[
                             {"ptr": c0, "lit": "false"},
                             {"ptr": c1, "lit": "true"}])])

    def test_elseif_cond_phase(self):
        s = sc(ifx((LITF, []), (COND, [])))
        self.assertEqual(chain(s, P + "/0/branches/0/cond"), [])
        self.assertEqual(chain(s, P + "/0/branches/1/cond"),
                         [guard(P + "/0", branch=1, phase="condition",
                                negated=[{"ptr": P + "/0/branches/0/cond",
                                          "lit": "false"}])])

    def test_loop_body_and_header(self):
        s = sc(ifx((LITT, [while_step(COND, step(
            call("Duel", "Destroy", name("g"))))])))
        inner = P + "/0/branches/0/body/body/0"
        self.assertEqual(chain(s, inner + "/body/body/0/expr"),
                         [guard(P + "/0", branch=0, taken=[
                             {"ptr": P + "/0/branches/0/cond",
                              "lit": "true"}]),
                          {"kind": "while", "step": inner,
                           "cond": inner + "/cond", "lit": None}])
        self.assertEqual(chain(s, P + "/0/branches/0/body/body/0/cond"),
                         [guard(P + "/0", branch=0, taken=[
                             {"ptr": P + "/0/branches/0/cond",
                              "lit": "true"}])])

    def test_repeat_fornum_forin(self):
        rep = {"node": "RepeatStep", "cond": COND,
               "body": {"node": "Block", "body": [
                   step(call("Duel", "Destroy", name("g")))]}}
        num = {"node": "ForNumStep", "var": "i", "start": LITT, "stop": LITF,
               "body": {"node": "Block", "body": [
                   step(call("Duel", "Destroy", name("g")))]}}
        num2 = {"node": "ForNumStep", "var": "i", "start": LITT,
                "stop": LITF, "step": LITT,
                "body": {"node": "Block", "body": [
                    step(call("Duel", "Destroy", name("g")))]}}
        inn = {"node": "ForInStep", "iter_exprs": [LITT, LITF],
               "body": {"node": "Block", "body": [
                   step(call("Duel", "Destroy", name("g")))]}}
        s = sc(rep, num, num2, inn)
        self.assertEqual(chain(s, P + "/0/body/body/0/expr"),
                         [{"kind": "repeat", "step": P + "/0",
                           "cond": P + "/0/cond", "lit": None}])
        self.assertEqual(chain(s, P + "/1/body/body/0/expr"),
                         [{"kind": "fornum", "step": P + "/1",
                           "ctrl": [P + "/1/start", P + "/1/stop"]}])
        self.assertEqual(chain(s, P + "/2/body/body/0/expr"),
                         [{"kind": "fornum", "step": P + "/2",
                           "ctrl": [P + "/2/start", P + "/2/stop",
                                    P + "/2/step"]}])
        self.assertEqual(chain(s, P + "/3/body/body/0/expr"),
                         [{"kind": "forin", "step": P + "/3",
                           "exprs": [P + "/3/iter_exprs/0",
                                     P + "/3/iter_exprs/1"]}])

    def test_closure_single_marker(self):
        inner = ifx((COND, [step(call("Duel", "Destroy", name("g")))]))
        s = sc({"node": "LocalAssign", "targets": [name("h")],
                "values": [funclit(inner)]},
               {"node": "LocalFuncDef", "name": "k", "func": funclit(inner)})
        cl1, cl2 = P + "/0/values/0", P + "/1/func"
        ifp = cl1 + "/body/body/0"
        want = [{"kind": "closure", "step": cl1},
                guard(ifp, branch=0, taken=[{"ptr": ifp + "/branches/0/cond",
                                             "lit": None}])]
        self.assertEqual(chain(s, cl1 + "/body/body/0/branches/0/body/"
                                  "body/0/expr"), want)
        self.assertEqual(chain(s, cl2 + "/body/body/0/branches/0/body/"
                                  "body/0/expr"),
                         [{"kind": "closure", "step": cl2},
                          guard(cl2 + "/body/body/0", branch=0,
                                taken=[{"ptr": cl2 + "/body/body/0"
                                                "/branches/0/cond",
                                        "lit": None}])])

    def test_unreachable_recorded_faithfully(self):
        s = sc(ifx((LITT, []), (LITF, [step(call("Duel", "Destroy",
                                                 name("g")))])))
        self.assertEqual(chain(s, P + "/0/branches/1/body/body/0/expr"),
                         [guard(P + "/0", branch=1, taken=[
                             {"ptr": P + "/0/branches/1/cond",
                              "lit": "false"}],
                             negated=[{"ptr": P + "/0/branches/0/cond",
                                       "lit": "true"}])])


class CollectTests(unittest.TestCase):
    def test_families_merge_order_and_none(self):
        out = collect([{"site": "A"}, {"site": "A"}, {"site": None}],
                      [{"witnesses": ["W", "W"],
                        "derivations": [{"ptrs": ["D1", "D2"]},
                                        {"ptrs": ["D1"]}]}],
                      ["R", "A"])
        self.assertEqual(out, {"A": ["site", "protocol_region"],
                               "W": ["witness"],
                               "D1": ["derivation"], "D2": ["derivation"],
                               "R": ["protocol_region"]})

    def test_region_flags_both_sides(self):
        inner_if = ifx((COND, []))
        sub = {"node": "LocalAssign", "targets": [name("h")],
               "values": [funclit(inner_if)]}
        s = sc(ifx((COND, [step(call("Duel", "Destroy", name("g")))])), sub)
        self.assertEqual(region_flags(chain(s, P + "/0/branches/0/body/"
                                               "body/0/expr"),
                                      s, P + "/0/branches/0/body/body/0"),
                         {"conditional": True, "looped": False})
        self.assertEqual(region_flags(chain(s, P + "/1"), s, P + "/1"),
                         {"conditional": True, "looped": False})


