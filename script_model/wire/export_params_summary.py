# -*- coding: utf-8 -*-
"""wire.export_params_summary — v8 parameters_summary：卡包折叠与定稿。

从已提交卡包（内嵌 actions/reasons 两键的原子行 + 本次 AST 根/维节点类型）
折叠两层摘要增量；驱动只在整卡提交时并入池账，参数失败卡零残留。分账：
rows=已提交原子数；parameter_error_cards 只计参数推导/联表阶段失败的去重
脚本 path；error_stages 固定 {actions,reasons,assembly} 按首个失败阶段加一，
和=卡数；基础导出与 S1–S3 失败不进此账（沿用 semantic_error_cards）。
两层 key_check 的 records/unique_path_site_atom/by_family 以全部成功记录为
分母，applicable 与族内维/根统计各取自己的适用域；去重指针按 (path,ptr)，
词项按出现次数。写出键序：计数映射经 plain 递归按排序键写出（含 by_family、
dimensions 族/维层、reasons 族层与各 Counter）——FAMILIES/DIMENSIONS 构造序
非排序序，族/维层不得按构造序；顶层 7 键、key_check 4 键与每维/族 schema 键
按构造序。零错误全池两层精确等于冻结 actions/reasons coverage 同字段投影。
"""
from collections import Counter

STATES = ("const", "non_literal", "missing")
FORMS = ("const", "composition", "opaque", "missing")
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


def _dim_slot():
    return {"rows": 0, "states": Counter({s: 0 for s in STATES}),
            "const_names": Counter(), "non_const_nodes": Counter()}


def _reason_bucket():
    return {"rows": 0, "root_states": Counter({s: 0 for s in STATES}),
            "syntax_forms": Counter({s: 0 for s in FORMS}),
            "root_nodes": Counter(), "root_const_names": Counter(),
            "term_occurrences": Counter(),
            "operator_occurrences": Counter({"+": 0, "|": 0}),
            "opaque_why": Counter()}


def new_pool():
    """池账起始：计数/Counter/去重指针集，finalize 时才转排序映射。"""
    return {"rows": 0, "parameter_error_cards": 0,
            "error_stages": dict.fromkeys(STAGES, 0),
            "applicable": {"actions": 0, "reasons": 0},
            "by_family": {"actions": Counter(), "reasons": Counter()},
            "instances": 0, "dimensions": {}, "reasons": {},
            "reason_ptrs": set(), "term_ptrs": set()}


def count_error(pool, stage):
    """参数失败分账：去重 path 由驱动保证一卡一计；stage 固定三键。"""
    assert stage in STAGES
    pool["parameter_error_cards"] += 1
    pool["error_stages"][stage] += 1


def fold(atoms, kinds):
    """单卡包 → 摘要增量（rows/applicable/instances 为 int，族内 Counter，
    指针为 (path,ptr) 集）；根/维节点类型取自本次 AST，缺失即装配缺陷。"""
    inc = {"rows": len(atoms), "instances": 0,
           "applicable": {"actions": 0, "reasons": 0},
           "by_family": Counter(r["atom_type"] for r in atoms),
           "dimensions": {}, "reasons": {},
           "reason_ptrs": set(), "term_ptrs": set()}
    for r in atoms:
        path, atom = r["path"], r["atom_type"]
        act, rea = r["actions"], r["reasons"]
        info = kinds[(path, r["site"], atom)]
        if act["applicable"]:
            inc["applicable"]["actions"] += 1
            for name, st in act["dimensions"].items():
                slot = inc["dimensions"].setdefault(atom, {}).setdefault(
                    name, _dim_slot())
                slot["rows"] += 1
                slot["states"][st["lit"]] += 1
                inc["instances"] += 1
                if st["lit"] == "const":
                    slot["const_names"][st["value"]] += 1
                elif st["lit"] == "non_literal":
                    kind = info["dims"].get(name)
                    if kind is None:
                        raise ValueError(f"dim_node_kind_missing {path} "
                                         f"{atom}/{name}")
                    slot["non_const_nodes"][kind] += 1
        if rea["applicable"]:
            inc["applicable"]["reasons"] += 1
            bucket = inc["reasons"].setdefault(atom, _reason_bucket())
            reason, syntax = rea["reason"], rea["syntax"]
            bucket["rows"] += 1
            bucket["root_states"][reason["lit"]] += 1
            bucket["syntax_forms"][syntax["form"]] += 1
            if reason["ptr"] is not None:
                inc["reason_ptrs"].add((path, reason["ptr"]))
                if info["root"] is None:
                    raise ValueError(f"root_node_kind_missing {path} {atom}")
                bucket["root_nodes"][info["root"]] += 1
            if reason["lit"] == "const":
                bucket["root_const_names"][reason["value"]] += 1
            for term in syntax["terms"]:
                bucket["term_occurrences"][term["name"]] += 1
                inc["term_ptrs"].add((path, term["ptr"]))
            bucket["operator_occurrences"].update(
                o["op"] for o in syntax["operators"])
            if syntax["why"] is not None:
                bucket["opaque_why"][syntax["why"]] += 1
    return inc


def _merge(dst, src):
    """槽位合并：int 逐键相加、Counter.update（不用 dict.update）。"""
    for key, value in src.items():
        if isinstance(value, Counter):
            dst[key].update(value)
        else:
            dst[key] += value


def accumulate(pool, inc):
    """整卡提交时并入池账：分账逐键相加、Counter.update、集合并。"""
    pool["rows"] += inc["rows"]
    pool["instances"] += inc["instances"]
    for layer in ("actions", "reasons"):
        pool["applicable"][layer] += inc["applicable"][layer]
        pool["by_family"][layer].update(inc["by_family"])
    for fam, dims in inc["dimensions"].items():
        for name, slot in dims.items():
            dst = pool["dimensions"].setdefault(fam, {}).setdefault(
                name, _dim_slot())
            _merge(dst, slot)
    for fam, bucket in inc["reasons"].items():
        _merge(pool["reasons"].setdefault(fam, _reason_bucket()), bucket)
    pool["reason_ptrs"] |= inc["reason_ptrs"]
    pool["term_ptrs"] |= inc["term_ptrs"]


def plain(value):
    """计数映射递归按排序键写出；普通 dict 保留调用方给定的固定次序。"""
    if isinstance(value, Counter):
        return dict(sorted(value.items()))
    if isinstance(value, dict):
        return {k: plain(x) for k, x in value.items()}
    return value


def _key_check(rows, applicable):
    return {"records": rows, "unique_path_site_atom": rows,
            "applicable": applicable, "not_applicable": rows - applicable}


def finalize(pool):
    """定稿：错误账闭合断言后，族/维层 sorted 展开、计数映射递归排序。"""
    assert sum(pool["error_stages"].values()) == \
        pool["parameter_error_cards"], "error_stages 与卡数不闭合"
    return {"schema_version": 1, "rows": pool["rows"],
            "parameter_error_cards": pool["parameter_error_cards"],
            "error_stages": dict(pool["error_stages"]),
            "scope_notes": dict(SCOPE_NOTES),
            "actions": {
                "key_check": _key_check(pool["rows"],
                                        pool["applicable"]["actions"]),
                "by_family": dict(sorted(
                    pool["by_family"]["actions"].items())),
                "dimension_instances": pool["instances"],
                "dimensions": plain({fam: dict(sorted(dd.items()))
                                     for fam, dd in sorted(
                                         pool["dimensions"].items())})},
            "reasons": {
                "key_check": _key_check(pool["rows"],
                                        pool["applicable"]["reasons"]),
                "by_family": dict(sorted(
                    pool["by_family"]["reasons"].items())),
                "reasons": plain({fam: dict(bucket) for fam, bucket
                                  in sorted(pool["reasons"].items())}),
                "unique_reason_pointers": len(pool["reason_ptrs"]),
                "unique_term_pointers": len(pool["term_ptrs"])}}
