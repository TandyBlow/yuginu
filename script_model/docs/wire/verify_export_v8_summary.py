# -*- coding: utf-8 -*-
"""独立 v8 核验（摘要面）：parameters_summary 独立重算+冻结投影+分账闭合。

零生产导入（不导入 v8 装配器/统计器）。节点类型（维 non_const_nodes 与
reason root_nodes）不在内嵌行里——按计划「回查本次 AST」，由源证据重放面
verify_export_v8_source（仅复用已关闭独立镜像）提供。独立折叠结果与
coverage.parameters_summary 精确相等；键序契约（schema 键构造序、计数映射
与族/维层排序键）；分账闭合（error_stages 和=卡数并与 parameter_ 前缀
error gap 逐 path/stage 对账、records=rows、applicable 分账、Σ维行=
instances、unique 指针=独立重数）；给出旁路 coverage 时两层等于冻结投影。
"""
import argparse
import collections
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from verify_export_v8_source import replay, retally

TOP = ["schema_version", "rows", "parameter_error_cards", "error_stages",
       "scope_notes", "actions", "reasons"]
KEYCHECK = ["records", "unique_path_site_atom", "applicable",
            "not_applicable"]
ACT_KEYS = ["key_check", "by_family", "dimension_instances", "dimensions"]
REA_KEYS = ["key_check", "by_family", "reasons", "unique_reason_pointers",
            "unique_term_pointers"]
SLOT_KEYS = ["rows", "states", "const_names", "non_const_nodes"]
BUCKET_KEYS = ["rows", "root_states", "syntax_forms", "root_nodes",
               "root_const_names", "term_occurrences",
               "operator_occurrences", "opaque_why"]
STAGES = ("actions", "reasons", "assembly")
SCOPE_NOTES = {
    "actions": "step-3 调用点参数事实（维三态/常量原名照录）：non_literal="
               "存在实参且根为非 ConstRef 的节点形态记录，ptr 指向实参子树；"
               "不求值、不折叠表达式、不推定 cost/effect；本层指针不在 "
               "guards 四族档案保证内",
    "reasons": "REASON 源码参数与符号语法（根三态/四形态/词项运算树）："
               "non_literal 含 Name/Lit/BinOp/Call/Invoke 等根形态，opaque "
               "记首阻断；不求值、不沿绑定求值、不推定 cost/effect；本层"
               "指针不在 guards 四族档案保证内"}


def strict_equal(a, b):
    """递归精确比较：bool 独立于 int、int 独立于 float、dict 键序也算
    （方法同已关闭 verify_reasons_contract._strict_equal）。"""
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a == b
    if isinstance(a, (int, float)) or isinstance(b, (int, float)):
        return type(a) is type(b) and a == b
    if isinstance(a, dict) and isinstance(b, dict):
        return list(a) == list(b) and all(strict_equal(a[k], b[k])
                                          for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(strict_equal(x, y)
                                        for x, y in zip(a, b))
    if isinstance(a, (dict, list)) or isinstance(b, (dict, list)):
        return False
    return type(a) is type(b) and a == b


def _is_nonneg_int(value):
    return isinstance(value, int) and not isinstance(value, bool) \
        and value >= 0


def check_errors(art, ps):
    """错误分账独立对账：parameter_ 前缀 error gap 的 path 去重与 stage。"""
    staged = collections.Counter()
    cards = set()
    for line in (pathlib.Path(art) / "gaps.jsonl").read_text(
            encoding="utf-8").splitlines():
        gap = json.loads(line)
        message = gap["detail"].get("exception", "") \
            if gap["gap_kind"] == "error" else ""
        if message.startswith("parameter_"):
            cards.add(gap["path"])
            staged[message.split(":", 1)[0][len("parameter_"):]] += 1
    assert staged.keys() <= set(STAGES), "unknown parameter stage"
    assert len(cards) == ps["parameter_error_cards"], "error cards"
    assert dict(staged) == {k: v for k, v in ps["error_stages"].items()
                            if v}, "error stages"
    assert sum(ps["error_stages"].values()) == ps["parameter_error_cards"]


def check_order(ps):
    """键集与固定键序：schema 键按构造序、计数映射与族/维层按排序键。"""
    assert list(ps) == TOP and ps["schema_version"] == 1
    assert list(ps["scope_notes"]) == ["actions", "reasons"] \
        and all(ps["scope_notes"].values())
    assert list(ps["error_stages"]) == list(STAGES)
    assert list(ps["actions"]) == ACT_KEYS and list(ps["reasons"]) == REA_KEYS
    for layer in ("actions", "reasons"):
        assert list(ps[layer]["key_check"]) == KEYCHECK
    dims = ps["actions"]["dimensions"]
    assert list(dims) == sorted(dims), "dim families sorted"
    for dd in dims.values():
        assert list(dd) == sorted(dd), "dims sorted"
        for slot in dd.values():
            assert list(slot) == SLOT_KEYS, "dim slot schema order"
            for key in ("states", "const_names", "non_const_nodes"):
                assert list(slot[key]) == sorted(slot[key]), key
    reasons = ps["reasons"]["reasons"]
    assert list(reasons) == sorted(reasons), "reason families sorted"
    for bucket in reasons.values():
        assert list(bucket) == BUCKET_KEYS, "bucket schema order"
        for key in BUCKET_KEYS[1:]:
            assert list(bucket[key]) == sorted(bucket[key]), key


def verify(art, db, acts_cov=None, reas_cov=None, report=None):
    """art= v8 产物目录；db=源库（重放节点类型）；给出旁路 coverage 时
    另做零错误池的冻结投影相等。返回独立重算摘要。"""
    art = pathlib.Path(art)
    atoms = [json.loads(line) for line in
             (art / "atoms.jsonl").read_text(encoding="utf-8").splitlines()]
    kinds, _pointers = replay(atoms, db)
    want = retally(atoms, kinds)
    ps = json.loads((art / "coverage.json").read_text(encoding="utf-8"))[
        "parameters_summary"]
    assert strict_equal(ps["schema_version"], 1), "summary schema_version"
    assert strict_equal(ps["rows"], want["rows"]), "summary rows/types"
    assert strict_equal(ps["actions"], want["actions"]), \
        "actions retally mismatch"
    assert strict_equal(ps["reasons"], want["reasons"]), \
        "reasons retally mismatch"
    assert _is_nonneg_int(ps["parameter_error_cards"]) \
        and all(_is_nonneg_int(v) for v in ps["error_stages"].values()), \
        "error ledger types"
    assert strict_equal(ps["scope_notes"], SCOPE_NOTES), "scope_notes 契约"
    check_order(ps)
    check_errors(art, ps)
    if acts_cov:
        acov = json.loads(pathlib.Path(acts_cov).read_text(encoding="utf-8"))
        assert strict_equal(ps["actions"],
                            {k: acov[k] for k in ACT_KEYS}), \
            "actions frozen projection"
    if reas_cov:
        rcov = json.loads(pathlib.Path(reas_cov).read_text(encoding="utf-8"))
        assert strict_equal(ps["reasons"],
                            {k: rcov[k] for k in REA_KEYS}), \
            "reasons frozen projection"
    if report:
        pathlib.Path(report).write_text(
            json.dumps({"rows": ps["rows"], "retally": "passed",
                        "frozen_projection": bool(acts_cov and reas_cov)},
                       ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8")
    return ps


if __name__ == "__main__":
    here = pathlib.Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--art", type=pathlib.Path, default=here / "export_v8")
    parser.add_argument("--db", default="script_model/_out/v2.sqlite3")
    parser.add_argument("--actions", type=pathlib.Path,
                        default=here / "semantics-actions"
                               / "semantics-actions-coverage.json")
    parser.add_argument("--reasons", type=pathlib.Path,
                        default=here / "semantics-reasons"
                               / "semantics-reasons-coverage.json")
    parser.add_argument("--report", type=pathlib.Path,
                        default=here / "export-v8-summary-verification.json")
    args = parser.parse_args()
    ps = verify(args.art, args.db, args.actions, args.reasons, args.report)
    print(json.dumps({"rows": ps["rows"],
                      "parameter_error_cards":
                          ps["parameter_error_cards"]},
                     ensure_ascii=False))
