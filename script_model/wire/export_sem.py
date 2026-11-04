# -*- coding: utf-8 -*-
"""wire.export_sem — S4 v7 逐卡语义装配：S1/S2/S3 结论内嵌 atoms 行。

只调用已冻结的语义模块（零判据改动）：S1 build_context+conclude、
S2 Engine/Gates/scan_function/LegacySearch+_row、S3 collect+chain。
身份契约：S1/S2 与 atoms 按完整 (path,site,atom_type) 三元键联表并核对
function——重复/缺失/错配即 raise（外层对 error 卡整卡清空，不提交）；
S3 按 (path,site) 取行级链。enrich 就地在每行尾部追加 semantics/targets/
guards 三键（旧键序不动 → 行字节前缀=v6 行）。region 站点取自本轮协议
组；不读任何冻结旁路文件。摘要增量只从成功卡包累计，S3 按档案计不重复
累计内嵌链。
"""
import collections

from .attribution import build_context, conclude
from .guards import chain, collect
from .legacy_search import LegacySearch
from .summon_structure import nodes
from .targets import Engine
from .targets_gates import Gates
from .targets_run import _row, scan_function
from .walk import escape

_S1_DROP = ("path", "site", "atom_type", "function", "registrations")
_S2_DROP = ("path", "site", "atom_type", "function")
_SCOPE_NOTES = {
    "semantics": "S1 归属/阶段结论；effect_attribution/phase/unknown_reasons "
                 "按冻结 S1 证明边界（closure/lib/chain 截断保守留白）",
    "targets": "S2 目标来源；origin/派生链/见证按冻结 S2 边界，legacy "
               "SEARCH 三元组为兼容复算结论",
    "guards": "S3 行级 site 守卫链（只记录不评估）；S1 调用链证据指针不在 "
              "guards.jsonl 四族档案保证内",
    "legacy": "旧 effects/effect_context_status/schema_notes 继续描述旧字段"}


def _indexed(rows):
    out = {}
    for r in rows:
        key = (r["path"], r["site"], r["atom_type"])
        if key in out:
            raise ValueError(f"sem_duplicate_key {key[0]} {key[1]} {key[2]}")
        out[key] = r
    return out


def _engines(script, ctx):
    engines, legacy = {}, LegacySearch()
    id2ptr = {id(n): p for p, n in nodes(script, "")}
    for fname, fndef in (script.get("functions") or {}).items():
        engine = Engine(fname, list(fndef.get("params") or []),
                        ctx["entries_of"], id2ptr,
                        Gates(fndef.get("body"),
                              f"/functions/{escape(fname)}/body"))
        scan_function(engine, legacy, script, fname)
        engines[fname] = engine
    return engines, legacy


def enrich(script, atoms, groups, path):
    """语义装配：返回 (guard_rows, 摘要增量)；失败 raise。atoms 行就地
    尾追三键；error 卡由外层整卡清空，不提交半成品。"""
    ctx = build_context(script)
    s1 = _indexed([conclude(ctx, r) for r in atoms])
    engines, legacy = _engines(script, ctx)
    s2 = _indexed([_row(script, r, engines, legacy) for r in atoms])
    region_sites = {r["site"] for g in groups for r in g["regions"]}
    ptr_fams = collect(atoms, list(s2.values()), region_sites)
    guard_rows = [{"path": path, "ptr": p, "families": fams,
                   "guards": chain(script, p)}
                  for p, fams in sorted(ptr_fams.items())]
    ptr_guards = {r["ptr"]: r["guards"] for r in guard_rows}
    for a in atoms:
        key = (a["path"], a["site"], a["atom_type"])
        r1, r2 = s1[key], s2[key]
        if r1["function"] != a["function"] or r2["function"] != a["function"]:
            raise ValueError(f"sem_function_mismatch {key[0]} {key[1]} "
                             f"{key[2]}")
        a["semantics"] = {k: v for k, v in r1.items() if k not in _S1_DROP}
        a["targets"] = {k: v for k, v in r2.items() if k not in _S2_DROP}
        a["guards"] = ptr_guards[a["site"]]
    return guard_rows, _tally(atoms, guard_rows)


def _tally(atoms, guard_rows):
    c = collections.Counter
    s1 = {"rows": len(atoms), "by_status": c(),
          "resolution_complete": {"true": 0, "false": 0},
          "phase_known_by_role": c(), "phase_open_by_reason": c()}
    s2 = {"rows": len(atoms), "applicable": 0, "not_applicable": 0,
          "by_origin": c(), "unknown_by_reason": c(),
          "legacy_search": {"rows": 0, "confirmed": 0, "unresolved": 0}}
    for a in atoms:
        sem, t = a["semantics"], a["targets"]
        att = sem["effect_attribution"]
        s1["by_status"][att["status"]] += 1
        s1["resolution_complete"]["true" if att["resolution_complete"]
            else "false"] += 1
        ph = sem["phase"]
        (s1["phase_known_by_role"] if ph["value"]
         else s1["phase_open_by_reason"])[ph["value"] or ph["reason"]] += 1
        if t["applicable"]:
            s2["applicable"] += 1
            s2["by_origin"][t["origin"]] += 1
            if t["origin"] == "unknown":
                s2["unknown_by_reason"][t["unknown_reason"]] += 1
        else:
            s2["not_applicable"] += 1
        if a["atom_type"] == "SEARCH":
            s2["legacy_search"]["rows"] += 1
            link = (t.get("legacy_search") or {}).get("linkage")
            # 缺参早返行无 legacy_search（合法保守记录）：计入 unresolved，
            # rows 恒等于 confirmed+unresolved
            s2["legacy_search"]["confirmed" if link == "confirmed"
                else "unresolved"] += 1
    s3 = {"rows": len(guard_rows), "families": c(), "guard_kinds": c(),
          "closure_crossings": 0}
    for g in guard_rows:
        s3["families"].update(g["families"])
        for el in g["guards"]:
            s3["guard_kinds"][el["kind"]] += 1
            s3["closure_crossings"] += el["kind"] == "closure"
    return {"s1": s1, "s2": s2, "s3": s3}


def new_summary():
    c = collections.Counter
    blank = lambda: {"rows": 0, "by_status": c(),
                     "resolution_complete": {"true": 0, "false": 0},
                     "phase_known_by_role": c(),
                     "phase_open_by_reason": c()}
    b2 = lambda: {"rows": 0, "applicable": 0, "not_applicable": 0,
                  "by_origin": c(), "unknown_by_reason": c(),
                  "legacy_search": {"rows": 0, "confirmed": 0,
                                    "unresolved": 0}}
    b3 = lambda: {"rows": 0, "families": c(), "guard_kinds": c(),
                  "closure_crossings": 0}
    return {"schema_version": 1, "rows": 0, "semantic_error_cards": 0,
            "s1": blank(), "s2": b2(), "s3": b3()}


def add_summary(pool, inc):
    """池级累积卡包增量（Counter.update / 分账逐键相加 / 计数相加）。"""
    pool["rows"] += inc["s1"]["rows"]
    for layer in ("s1", "s2", "s3"):
        for k, v in inc[layer].items():
            dst = pool[layer][k]
            if isinstance(v, collections.Counter):
                dst.update(v)
            elif isinstance(v, dict):
                for kk, vv in v.items():
                    dst[kk] += vv
            else:
                pool[layer][k] += v


def finalize_summary(pool):
    def plain(v):
        if isinstance(v, collections.Counter):
            return dict(sorted(v.items()))
        if isinstance(v, dict):
            return {k: plain(x) for k, x in v.items()}
        return v

    out = {"schema_version": pool["schema_version"], "rows": pool["rows"],
           "semantic_error_cards": pool["semantic_error_cards"],
           "scope_notes": _SCOPE_NOTES}
    for layer in ("s1", "s2", "s3"):
        out[layer] = {k: plain(v) for k, v in pool[layer].items()}
    return out
