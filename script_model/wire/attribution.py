# -*- coding: utf-8 -*-
"""wire.attribution — semantics 行装配：归属/阶段结论 + 证据打包。

状态：attributed（唯一 entry）/ attributed_candidate（仅 aux 工厂候选
entry，S1b 固定约束：槽位与效果绑定证据补齐前不升级）/ multi_attributed
（多 (effect,role)，不择优）/ unattributed。entry=（effect_index, role）
聚合，mechanisms 并列保留（同 entry 可 direct+via_value 双证据）。
阶段：call/direct 继承入口 role、attr_registration 取槽位 role；仅候选
entry → slot_semantics_undeclared；多 role 可比冲突 → phase_conflict。
行主键 (path, site, atom_type)（23,162 记录身份，迁移表按记录计）。
"""
from . import chains
from .context import effect_refs
from .references import TOP, card_context
from .scanner import scan_edges

REASON_PRIORITY = ["closure_returned", "lib_definition", "chain_truncated",
                   "ambiguous_anchor", "receiver_unresolved",
                   "runtime_replacement_target", "undeclared_slot",
                   "aux_created_effect_untracked", "creation_span_missing",
                   "unclassified_consumer", "anchor_no_handler",
                   "top_level", "no_entry"]


def build_context(script):
    edges, dynamic = scan_edges(script)
    refs = effect_refs(script)
    handlers = {fn: sorted([r["effect_index"], r["role"]] for r in rs)
                for fn, rs in refs.items()}
    keys, top, assigns, params = card_context(script)
    entries_of = chains.entry_map(script, edges, handlers, params, assigns)
    return {"script": script, "edges": edges, "dynamic": dynamic,
            "handlers": handlers, "params": params, "assigns": assigns,
            "entries_of": entries_of,
            "lib": script.get("kind") == "lib"}


def _entry(entries, effect, role, mechanism, evidence):
    """每机制保留首个完整见证：同 (effect,role) 的多条路径不拼接成
    不存在的线性链（A01），机制并列与各自证据仍全保留。"""
    slot = entries.setdefault((effect, role),
                              {"effect_index": effect, "role": role,
                               "mechanisms": [], "evidence": []})
    if mechanism not in slot["mechanisms"]:
        slot["mechanisms"].append(mechanism)
        slot["evidence"].extend(e for e in evidence
                                if e not in slot["evidence"])


def conclude(ctx, record):
    script, fn = ctx["script"], record.get("function")
    site = record.get("site")
    entries, reasons, candidates = {}, [], False
    regs = chains.registrations(fn, ctx["edges"], script, ctx["handlers"],
                                ctx["params"], ctx["assigns"])
    closure = chains.closure_lexical(script, site) if site else False
    truncated = False
    if ctx["lib"]:
        reasons.append("lib_definition")
    elif closure:
        reasons.append("closure_returned")
    else:
        found, truncated = chains.reach_entries(fn, ctx["edges"],
                                                ctx["entries_of"])
        for origin, eff, role, mechanism, chain, ptr in found:
            own = mechanism if origin == fn else "call_chain"
            evidence = ([ptr] if ptr and origin == fn else []) + list(chain)
            _entry(entries, eff, role, own, evidence)
        for reg in regs:
            if reg["mechanism"] == "aux_factory" and reg["anchor"] is not None:
                _entry(entries, reg["anchor"], None, "aux_factory",
                       [reg["ptr"]])
                candidates = True
            elif reg["why"]:
                reasons.append(reg["why"])
        if truncated and "chain_truncated" not in reasons:
            reasons.append("chain_truncated")
        if not entries and not [r for r in reasons
                                if r != "chain_truncated"]:
            reasons.append(_no_entry_reason(ctx, fn))
    ordered = [entries[k] for k in
               sorted(entries, key=lambda k: (k[0], k[1] is None, k[1] or ""))]
    candidate_only = candidates and all(
        m == "aux_factory" for e in ordered for m in e["mechanisms"])
    if len(ordered) == 1 and not candidate_only:
        status = "attributed"
    elif ordered and candidate_only and len(ordered) == 1:
        status = "attributed_candidate"
    elif ordered:
        status = "multi_attributed"
    else:
        status = "unattributed"
    unknown = sorted(set(reasons), key=REASON_PRIORITY.index)
    row = {"path": record.get("path"), "site": site,
           "atom_type": record["atom_type"], "function": fn,
           "lib": ctx["lib"],
           "closure_lexical": closure,
           "chain_truncated": truncated,
           "effect_attribution": {
               "status": status,
               "entries": ordered,
               "resolution_complete": ctx["dynamic"] == 0 and not truncated},
           "phase": _phase(ordered, unknown, candidate_only),
           "unknown_reasons": unknown if status == "unattributed" else [],
           "registrations": [{"src": r["src"], "consumer": r["consumer"],
                              "mechanism": r["mechanism"],
                              "anchor": r["anchor"], "by": r["by"],
                              "why": r["why"], "ptr": r["ptr"]}
                             for r in regs]}
    return row


def _phase(ordered, unknown, candidate_only):
    if not ordered:
        return {"value": None, "reason": unknown[0] if unknown else "no_entry"}
    roles = {e["role"] for e in ordered if e["role"] is not None}
    if candidate_only or any(e["role"] is None for e in ordered) or not roles:
        # 存在未声明槽位候选：主阶段保持未知；已知角色仅作解释信息保留
        out = {"value": None, "reason": "slot_semantics_undeclared"}
        if roles:
            out["roles"] = sorted(roles)
        return out
    if len(roles) == 1:
        return {"value": next(iter(roles)), "reason": None}
    return {"value": None, "reason": "phase_conflict",
            "roles": sorted(roles)}


def _no_entry_reason(ctx, fn):
    for edge in ctx["edges"]:
        if edge["mechanism"] == "call" and edge["dst"] == fn:
            return "top_level" if edge["src"] == TOP else "no_entry"
    return "no_entry"
