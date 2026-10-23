# -*- coding: utf-8 -*-
"""wire.ledger — coverage.json：真实完成度账本（确定性构造）。

- families：状态 ∈ 未实现/部分支持/已实现/已验证；本批三类均「部分支持」
  + mapper_available + 已实现规则——交叉命中不升级类级状态；
- reviewed_source_sites_check：证据=冻结 DESTROY 账本（bindings.csv，
  sha256 入账），分别报告事实条数/唯一位置数/命中/缺失；子集范围无证据时
  not_applicable；
- no_detected_gap_rate：分子=ok_records+ok_empty（排除 error、计全部四种
  gap），卡与库分母分开；semantic_completeness=not_yet_measurable。
"""
import collections
import csv
import hashlib
import pathlib

_FAMILY_METHOD = {"LP_RECOVER": "Recover", "DESTROY": "Destroy",
                  "SEARCH": "SendtoHand", "DRAW": "Draw",
                  "LP_DAMAGE": "Damage"}

FAMILIES = {
    "LP_RECOVER": {"status": "partial_support", "mapper_available": True,
                   "rules": ["Duel.Recover(玩家,数量,reason)→LP_RECOVER；"
                             "数量仅字面量记录，quantity 恒 None（动态数值未追踪）"]},
    "DESTROY": {"status": "partial_support", "mapper_available": True,
                "rules": ["Duel.Destroy(组,reason)→DESTROY；目标表达式保真"
                          "（_src 摘要），quantity 恒 None"]},
    "SEARCH": {"status": "partial_support", "mapper_available": True,
               "rules": ["Duel.SendtoHand 组实参赋值时点来源：LOCATION_DECK 选卡→"
                         "confirmed、显式非 DECK→规则排除不落记录、否则 unresolved；"
                         "跨函数/遮蔽视为未解析"]},
    "DRAW": {"status": "partial_support", "mapper_available": True,
             "rules": ["Duel.Draw(玩家,张数,reason)→DRAW 候选；player/张数/reason "
                       "保留原始表达式，张数字面量可解析、动态记 None；不默认 "
                       "DRAW_PURE——抽后 reveal/discard/return/banish 细分与对象"
                       "归属未证明；字面量张数≤0 规则排除"]},
    "LP_DAMAGE": {"status": "partial_support", "mapper_available": True,
                  "rules": ["Duel.Damage(玩家,数值,reason)→LP_DAMAGE 候选；参数"
                            "保留同 DRAW，对象玩家以原始表达式为准、不默认对方；"
                            "字面量数值≤0 规则排除"]},
}

SCHEMA_NOTES = [
    "effects/effect_context_status 仅证明直接源码引用（handlers 键→fn/<名>），"
    "Clone 继承/匿名回调/别名/动态绑定不在范围内；no_direct_reference≠helper",
    "缺口扫描源=functions{}.body+top_body 规范语句树（Call+Invoke 双形态），"
    "不扫 effects/creation/attrs 派生索引；site 为 RFC 6901 JSON Pointer，"
    "可回查原 JSON 节点（函数名为完整键）；未支持 API 含查询/提示/选卡接口，"
    "不等同待开发动作族",
    "no_detected_gap_rate 只表示当前扫描范围内未发现缺口，"
    "semantic_completeness 尚不可测（未知数量/未追 helper/未解析归属仍开放）",
    "quantity 恒 None（未知不默认 1）；SEARCH unresolved、值来源限制见 fields",
    "DRAW/LP_DAMAGE 为 Lua 调用候选：不默认 DRAW_PURE 或对象归属（legacy 文本"
    "细分需后继行为语境）；player_expr/amount_expr/reason_expr 为参数级 "
    "JSON Pointer（site+args/i，可解析回原 AST 子树）——表达式保真（expr 字段）"
    "与值已解析（amount 字段）在 fields 分列；site_accounting 把该族全部调用点"
    "分计 mapped/rule_excluded/unsupported，三者和=调用点总数",
]


def _sha(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()


def _rates(rows):
    total = len(rows)
    ok = sum(1 for r in rows if r["status"] in ("ok_records", "ok_empty"))
    no_err = sum(1 for r in rows if r["status"] != "error")
    pct = lambda n: round(n / total, 6) if total else None  # noqa: E731
    return {"total": total, "no_error": no_err,
            "traversal_success_rate": pct(no_err),
            "no_detected_gap_rate": pct(ok)}


def finalize_card(card, n_atoms, n_gaps):
    """逐卡状态：error > v2_partial > gaps_detected > ok_records > ok_empty
    （ok_records=有原子且无已检测缺口；ok_empty=原子与缺口全零且 v2 complete）。"""
    if card.get("errors"):
        status = "error"
    elif card.get("v2_status") == "partial":
        status = "v2_partial"
    elif n_gaps:
        status = "gaps_detected"
    elif n_atoms:
        status = "ok_records"
    else:
        status = "ok_empty"
    return {"card_id": card.get("card_id"), "source_kind": card["source_kind"],
            "path": card["path"], "status": status,
            "n_atoms": n_atoms, "n_gaps": n_gaps}


def _fields(atoms):
    stats = {}

    def bump(family, field, known):
        slot = stats.setdefault(family, {}).setdefault(field, {"known": 0,
                                                               "unknown": 0})
        slot["known" if known else "unknown"] += 1
    for a in atoms:
        t = a["atom_type"]
        if t == "LP_RECOVER":
            bump(t, "amount", a.get("amount") is not None)
            bump(t, "player_arg", a.get("player_arg") is not None)
        elif t == "DESTROY":
            bump(t, "target", a.get("target") is not None)
        elif t == "SEARCH":
            bump(t, "source_locations", bool(a.get("source_locations")))
            link = a.get("linkage")
            stats.setdefault(t, {}).setdefault("linkage", {
                "confirmed": 0, "unresolved": 0})[link] += 1
        elif t in ("DRAW", "LP_DAMAGE"):
            bump(t, "amount", a.get("amount") is not None)
            bump(t, "amount_src", a.get("amount_src") is not None)
            bump(t, "player_arg", a.get("player_arg") is not None)
            bump(t, "reason", a.get("reason") is not None)
            for field in ("player_expr", "amount_expr", "reason_expr"):
                bump(t, field, a.get(field) is not None)
        bump(t, "quantity", a.get("quantity") is not None)
        bump(t, "effects", bool(a.get("effects")))
    return stats


def reviewed_source_sites_check(evidence, atoms, selected_cards):
    """206 事实 / 唯一位置 (card, function, span)；命中=位置被导出。"""
    result = {"bindings_path": str(evidence) if evidence else None,
              "bindings_sha256": None, "facts_total": 0, "unique_sites": 0,
              "facts_in_scope": 0, "hits": 0, "misses": [],
              "result": "evidence_unavailable"}
    if not evidence or not pathlib.Path(evidence).is_file():
        return result
    result["bindings_sha256"] = _sha(evidence)
    owned = [r for r in csv.DictReader(open(evidence, encoding="utf-8",
                                            newline=""))
             if r["binding_method"] == "manual_ownership_correspondence"]
    exported = {(str(a["card_id"]), a.get("function"), str(a.get("span")))
                for a in atoms if a["atom_type"] == "DESTROY"}
    global_sites, sites, facts = set(), set(), 0
    for r in owned:
        fn, span, _jp = r["source_ref"].split("::")[1].split(":", 2)
        global_sites.add((r["card_id"], fn, span))
        if selected_cards is not None \
                and int(r["card_id"]) not in selected_cards:
            continue
        facts += 1
        sites.add((r["card_id"], fn, span))
    result.update(facts_total=len(owned), unique_sites=len(global_sites),
                  facts_in_scope=facts, unique_sites_in_scope=len(sites))
    if not facts:
        result["result"] = "not_applicable"
        return result
    misses = sorted(sites - exported)
    result.update(hits=len(sites) - len(misses), misses=misses[:20],
                  result="passed" if not misses else "failed")
    return result


def build_coverage(meta, per_card, atoms, gaps, evidence=None,
                   selected_cards=None, site_stats=None):
    histogram = collections.Counter()
    cards_by_method = collections.defaultdict(set)
    for g in gaps:
        if g["gap_kind"] == "unsupported_call":
            histogram[g["detail"]["method"]] += 1
            cards_by_method[g["detail"]["method"]].add(
                g["path"] or str(g["card_id"]))
    card_rows = [r for r in per_card if r["source_kind"] == "card"]
    lib_rows = [r for r in per_card if r["source_kind"] == "lib"]
    families = {name: {**spec, "site_accounting":
               {**{"mapped": 0, "rule_excluded": 0, "unsupported": 0},
                **dict(site_stats or {}).get(_FAMILY_METHOD[name], {})}}
               for name, spec in FAMILIES.items()}
    return {
        "schema_version": 1,
        "meta": {"build_zip_hash": meta.get("build_zip_hash"),
                 "row_counts": {"card": len(card_rows), "lib": len(lib_rows)},
                 "cards_selected_only": selected_cards is not None},
        "families": families,
        "reviewed_source_sites_check": reviewed_source_sites_check(
            evidence, atoms, selected_cards),
        "unsupported_api_histogram": {
            m: {"call_sites": n, "cards": len(cards_by_method[m])}
            for m, n in histogram.most_common()},
        "fields": _fields(atoms),
        "schema_notes": SCHEMA_NOTES,
        "per_card": per_card,
        "rates": {"cards": _rates(card_rows), "libs": _rates(lib_rows),
                  "semantic_completeness": "not_yet_measurable"},
    }
