# -*- coding: utf-8 -*-
"""wire DRAW/LP_DAMAGE 两族测试——对象/数值/分支/cost/helper/Invoke 全覆盖。

红线：不默认 DRAW_PURE 或对方伤害（player/amount 保留原始表达式，动态记
None）；字面量≤0 规则排除不落记录；Invoke 形态与 top_body 如实记
uncovered_wired_site；site_accounting 三分类和=调用点总数。
"""
import json
import os
import tempfile
import unittest

from .export_fixtures import _card, _duel, _make_db, _step


def _draw(count="2", player="tp", reason="REASON_EFFECT", method="Draw"):
    """完整 Duel.<method> 调用节点；count/player 可为表达式节点或名字 id。"""
    args = [player if isinstance(player, dict)
            else {"node": "Name", "id": player}]
    args.append(count if isinstance(count, dict)
                else {"node": "Lit", "value": count} if isinstance(count, int)
                else {"node": "Name", "id": count})
    if reason:
        args.append({"node": "ConstRef", "name": reason})
    return {"node": "Call", "callee": _duel(method)["callee"], "args": args}


def _call(expr):
    """fndef：body 指向 Block 节点（map_script 取 fndef['body'] 再进 Block）。"""
    return {"body": {"node": "Block", "body": [_step(expr)]}}


class WireDrawDamageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = os.path.join(self.tmp.name, "v2.sqlite3")
        self.out = os.path.join(self.tmp.name, "out")

    def tearDown(self):
        self.tmp.cleanup()

    def _run(self, scripts, **kw):
        rows = [(s["source"]["path"], "card", s.get("status", "complete"),
                 "a" * 64, json.dumps(s)) for s in scripts]
        _make_db(self.db, rows)
        from ..export import DEFAULT_BUILD_ZIP_HASH, run_export
        kw.setdefault("expect_zip", DEFAULT_BUILD_ZIP_HASH)
        return run_export(self.db, self.out, **kw)

    def _load(self, name):
        return [json.loads(line) for line in
                open(os.path.join(self.out, name), encoding="utf-8")]

    def test_literal_draw_with_context(self):
        effects = [{"handlers": {"operation": "fn/c40.op"}}]
        self._run([_card(40, {"c40.op": _call(_draw(2))}, effects=effects)])
        atom = self._load("atoms.jsonl")[0]
        self.assertEqual(atom["atom_type"], "DRAW")
        self.assertEqual(atom["amount"], 2)
        self.assertEqual(atom["player_arg"], "tp")
        self.assertEqual(atom["reason"], "REASON_EFFECT")
        self.assertEqual(atom["amount_src"], "2")
        self.assertEqual(atom["quantity"], None)
        self.assertEqual(atom["effects"][0]["role"], "operation")
        self.assertEqual(atom["effect_context_status"], "direct_reference")
        self.assertEqual(atom["player_expr"], atom["site"] + "/args/0")
        self.assertEqual(atom["amount_expr"], atom["site"] + "/args/1")
        self.assertEqual(atom["reason_expr"], atom["site"] + "/args/2")

    def test_dynamic_amount_stays_unknown(self):
        self._run([_card(41, {"c41.op": _call(_draw("n"))})])
        atom = self._load("atoms.jsonl")[0]
        self.assertEqual(atom["amount"], None)
        self.assertEqual(atom["amount_src"], "n")
        self.assertEqual(atom["atom_type"], "DRAW")

    def test_player_expression_not_defaulted(self):
        from .export_fixtures import resolve_pointer
        opponent = {"node": "BinOp", "op": "-", "lhs": {"node": "Lit",
                    "value": 1}, "rhs": {"node": "Name", "id": "tp"}}
        mult = {"node": "BinOp", "op": "*", "lhs": {"node": "Name", "id": "ct"},
                "rhs": {"node": "Lit", "value": 100}}
        scripts = {42: _card(42, {"c42.op": _call(
            _draw(500, player=opponent, method="Damage"))}),
            47: _card(47, {"c47.op": _call(
                _draw(mult, player="tp", reason="REASON_BATTLE",
                      method="Damage"))})}
        self._run(list(scripts.values()))
        atoms = {a["card_id"]: a for a in self._load("atoms.jsonl")}
        a1, a2 = atoms[42], atoms[47]
        for atom in (a1, a2):
            self.assertEqual(atom["atom_type"], "LP_DAMAGE")
        # 摘要字段：动态表达式压缩为节点类型摘要（两族一致）
        self.assertEqual(a1["player_arg"], "<BinOp>")
        self.assertEqual(a2["amount_src"], "<BinOp>")
        # 表达式字段：参数级 Pointer 可还原回原 AST 子树，且互不相同
        n1 = resolve_pointer(scripts[42], a1["player_expr"])
        self.assertEqual((n1["op"], n1["lhs"]["value"], n1["rhs"]["id"]),
                         ("-", 1, "tp"))
        n2 = resolve_pointer(scripts[47], a2["amount_expr"])
        self.assertEqual((n2["op"], n2["rhs"]["value"]), ("*", 100))
        self.assertNotEqual(n1, n2)
        self.assertEqual(a2["reason_expr"], a2["site"] + "/args/2")
        self.assertEqual(a2["reason"], "REASON_BATTLE")

    def test_literal_zero_rule_excluded(self):
        code, _ = self._run([_card(43, {"c43.op": _call(_draw(0))})])
        self.assertEqual(code, 0)
        self.assertEqual(code, 0)
        self.assertEqual(self._load("atoms.jsonl"), [])
        coverage = json.load(open(os.path.join(self.out, "coverage.json"),
                                  encoding="utf-8"))
        acc = coverage["families"]["DRAW"]["site_accounting"]
        self.assertEqual(acc, {"mapped": 0, "rule_excluded": 1,
                               "unsupported": 0})
        self.assertEqual(coverage["families"]["DRAW"]["status"],
                         "partial_support")

    def test_conditional_branch_and_cost_role(self):
        branch = {"node": "IfStep", "span": 7, "branches": [
            {"cond": {"node": "Name", "id": "flag"},
             "body": {"node": "Block", "body": [_step(_draw(1))]}}]}
        functions = {"c44.op": {"body": {"node": "Block", "body": [branch]}},
                     "c44.cost": _call(_draw(1, player="1-tp"))}
        effects = [{"handlers": {"operation": "fn/c44.op",
                                 "cost": "fn/c44.cost"}}]
        self._run([_card(44, functions, effects=effects)])
        atoms = {a["function"]: a for a in self._load("atoms.jsonl")}
        self.assertEqual(atoms["c44.op"]["atom_type"], "DRAW")
        self.assertEqual(atoms["c44.cost"]["effects"][0]["role"], "cost")

    def test_missing_param_no_dangling_pointer(self):
        from .export_fixtures import resolve_pointer
        call = _draw(1, reason=None)
        self._run([_card(48, {"c48.op": _call(call)})])
        atom = self._load("atoms.jsonl")[0]
        self.assertEqual(atom["reason"], None)
        self.assertEqual(atom["reason_expr"], None)  # 缺参不生成悬空 Pointer
        self.assertEqual(atom["amount_expr"], atom["site"] + "/args/1")
        self.assertEqual(atom["player_expr"], atom["site"] + "/args/0")
        self.assertEqual(resolve_pointer(call, "/args/1")["value"], 1)
        coverage = json.load(open(os.path.join(self.out, "coverage.json"),
                                  encoding="utf-8"))
        expr = {k: v for k, v in coverage["fields"]["DRAW"].items()
                if "expr" in k}
        self.assertEqual(expr["reason_expr"]["known"], 0)
        self.assertEqual(expr["reason_expr"]["unknown"], 1)

    def test_invoke_form_is_uncovered(self):
        invoke = {"node": "Invoke", "method": "Draw",
                  "obj": {"node": "Name", "id": "Duel"}, "args": []}
        self._run([_card(45, {"c45.op": _call(invoke)})])
        gaps = self._load("gaps.jsonl")
        self.assertEqual(gaps[0]["gap_kind"], "uncovered_wired_site")
        self.assertEqual(gaps[0]["detail"], {"method": "Draw",
                                             "form": "Invoke"})

    def test_site_accounting_sums_to_sites(self):
        functions = {"c46.a": _call(_draw(1)),
                     "c46.b": _call(_draw(0)),
                     "c46.c": _call(_duel("Shuffle"))}
        self._run([_card(46, functions)])
        coverage = json.load(open(os.path.join(self.out, "coverage.json"),
                                  encoding="utf-8"))
        acc = coverage["families"]["DRAW"]["site_accounting"]
        self.assertEqual(acc["mapped"] + acc["rule_excluded"]
                         + acc["unsupported"], 2)
        self.assertNotIn("Shuffle", coverage["families"])
        kinds = {g["gap_kind"] for g in self._load("gaps.jsonl")}
        self.assertEqual(kinds, {"unsupported_call"})


if __name__ == "__main__":
    unittest.main()
