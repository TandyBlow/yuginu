# -*- coding: utf-8 -*-
"""wire.ledger — coverage.json：真实完成度账本（确定性构造）。

- families：状态 ∈ 未实现/部分支持/已实现/已验证；十二族均「部分支持」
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
from .fields import field_counts as _fields
from .relationships import record_counts
from .family_rules import FAMILIES
from .summon_ledger import protocol_ledger

SCHEMA_NOTES = [
    "effects/effect_context_status 仅证明直接源码引用（handlers 键→fn/<名>），"
    "Clone 继承/匿名回调/别名/动态绑定不在范围内；no_direct_reference≠helper",
    "缺口扫描源=functions{}.body+top_body 规范语句树（Call+Invoke 双形态），"
    "不扫 effects/creation/attrs 派生索引；site 为 RFC 6901 JSON Pointer，"
    "可回查原 JSON 节点（函数名为完整键）；未支持 API 含查询/提示/选卡接口，"
    "不等同待开发动作族；记录对不齐调用点（records_without_site）按卡级 "
    "error 交付（exit 1），不静默出账",
    "no_detected_gap_rate 只表示当前扫描范围内未发现缺口，"
    "semantic_completeness 尚不可测（未知数量/未追 helper/未解析归属仍开放）",
    "quantity 恒 None（未知不默认 1）；SEARCH unresolved、值来源限制见 fields",
    "DRAW/LP_DAMAGE 为 Lua 调用候选：不默认 DRAW_PURE 或对象归属（legacy 文本"
    "细分需后继行为语境）；player_expr/amount_expr/reason_expr 为参数级 "
    "JSON Pointer（site+args/i，可解析回原 AST 子树）——表达式保真（expr 字段）"
    "与值已解析（amount 字段）在 fields 分列；site_accounting 把该族全部调用点"
    "分计 mapped/rule_excluded/unsupported，三者和=调用点总数",
    "SEND_TO_GY/BANISH 只证明 SendtoGrave/Remove 调用候选；target_expr/"
    "pos_expr/reason_expr 指向实际参数（缺参为 None），摘要不等于值已求解；"
    "quantity 未知，来源区域、目标所有者、cost/effect、破坏及除外细分均不默认。"
    "SEND_TO_GY 的 pos=None 只作稳定摘要占位，pos_expr 仅 BANISH 适用",
    "SEND_TO_HAND/SEND_TO_DECK 为基础调用候选，不自动等价旧 BOUNCE/SPIN/回收原子；"
    "目标/接收玩家/sequence/reason 仅保留表达式，额外实参仍可由 site 回查。"
    "SEND_TO_HAND 与 SEARCH 记录可共享 (path,site)，overlaps_with 表示记录重叠，"
    "不证明第二次动作；site_accounting 按族独立计，不可跨族相加当调用次数",
    "特召三 API 分别记录 direct/step/complete；Complete 为 protocol_event 而非"
    "额外召唤动作，契约 arity=0：带参调用不落 COMPLETE 记录、site 记 "
    "unsupported（uncovered_wired_site 入缺口账），参数不静默丢弃。"
    "special_summon_protocol 只关联同函数同块结构候选，helper/跳转/闭包与"
    "接收者不可证的 Invoke 阻断时 unresolved——opaque_invoke 理由现指接收者"
    "不可证（接收者 provenance：Duel.X 返回值、NATIVE_RETURN 白名单静态调用、"
    "handler 形参可证原生即放行关联；table.*/math.max·min 单实参/"
    "GetLabelObject 类不可证），invoke_receiver 三格与 invoke_barriers_released "
    "入账；循环/条件不求值，成功次数恒未知。"
    "组数、Step 位置数和 Complete 位置数不能当作实际召唤次数",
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
                   selected_cards=None, site_stats=None, protocol_groups=None,
                   invoke_stats=None):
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
                **dict(site_stats or {}).get(name, {})}}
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
        "record_accounting": record_counts(atoms),
        "special_summon_protocol": protocol_ledger(atoms, protocol_groups or [],
                                                   invoke_stats),
        "schema_notes": SCHEMA_NOTES,
        "per_card": per_card,
        "rates": {"cards": _rates(card_rows), "libs": _rates(lib_rows),
                  "semantic_completeness": "not_yet_measurable"},
    }
