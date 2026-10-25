# -*- coding: utf-8 -*-
"""wire.targets_run — S2 驱动：semantics-targets.jsonl + coverage（旁路）。

行身份与 S1 相同 (path, site, atom_type)，覆盖全部 23,162 记录键；八个
适用族按族槽分类（origin 与 derivations 分离）；DRAW/LP_DAMAGE/
LP_RECOVER/SPECIAL_SUMMON_COMPLETE 记 not_applicable（不计 unknown）；
适用族缺参记 unknown(missing_argument)。逐卡隔离，失败卡零行入 errors
结尾 exit 1；确定性：行按主键稳定排序、摘要无时间字段。SEARCH 行随带
legacy_search 复算三元组，与冻结 atoms 的一致由独立 verifier 硬闸。
"""
import collections
import json
import pathlib

from .attribution import build_context
from .chains import resolve
from .gate import DEFAULT_BUILD_ZIP_HASH, load_rows, sanitize
from .legacy_search import LegacySearch
from .semantics import _records
from .targets import Engine, FAMILY_APIS, FAMILY_TARGET_SLOTS
from .treewalk import duel_calls
from .walk import UNKNOWN, visit as _visit


def scan_function(engine, legacy, script, fname):
    """walk.visit 驱动单函数：目标族实参分类（live bindings）+ legacy 复算。
    遍历与 map._walk_calls 同形（含闭包内嵌调用——与冻结 ⑤ 口径一致）。"""

    def cb(expr, span, bindings):
        found = []
        duel_calls(expr, found)
        for name, node in found:
            fam = FAMILY_APIS.get(name)
            if fam is None:
                continue
            slot = FAMILY_TARGET_SLOTS[fam]
            args = node.get("args") or []
            arg = args[slot] if slot < len(args) else None
            engine.targets[id(node)] = {
                "family": fam, "arg": arg,
                "arg_ptr": engine.ptr(arg) if arg is not None else None,
                "desc": engine.classify(arg, bindings, fname)
                if arg is not None else None}

    def prov(value, bindings):
        d = engine.classify(value, bindings, fname)
        if d is None:
            return UNKNOWN
        if value.get("node") == "Name" and d.get("kind") != "unknown":
            return engine.desc(("alias", id(d), value.get("id")),
                               kind="alias", base=d, op="alias",
                               name=value.get("id"),
                               ptrs=[engine.ptr(value)])
        return d

    _visit((script.get("functions") or {})[fname].get("body"), {}, cb, prov)
    legacy.scan(script, fname)


def _row(script, record, engine, legacy):
    site, atom = record.get("site"), record["atom_type"]
    base = {"path": record.get("path"), "site": site, "atom_type": atom,
            "function": record.get("function")}
    if atom not in FAMILY_TARGET_SLOTS:
        return {**base, "applicable": False, "origin": None,
                "unknown_reason": "not_applicable"}
    info = engine.targets.get(id(resolve(script, site))) if site else None
    if info is None:
        return {**base, "applicable": True, "origin": "unknown",
                "unknown_reason": "unclassified_call"}
    if info["desc"] is None:
        return {**base, "applicable": True, "origin": "unknown",
                "unknown_reason": "missing_argument",
                "target_ptr": info["arg_ptr"]}
    origin, reason, locs, derivations, core = engine.unwrap(info["desc"])
    row = {**base, "applicable": True, "origin": origin,
           "unknown_reason": reason, "target_ptr": info["arg_ptr"],
           "derivations": derivations}
    if origin == "select":
        row["source_locations"] = locs
        row["witnesses"] = list(core.get("witnesses") or [])
    if origin == "handler_param":
        row["entry"] = [list(e) for e in
                        (engine.entries.get(core["function"]) or [])]
        row["param_index"] = core["param_index"]
    if origin == "engine_value":
        row["engine_api"] = core.get("api")
        if core.get("ptrs"):
            row["witnesses"] = list(core["ptrs"])
        if core.get("receiver") is not None:
            r_origin, r_reason, _l, _d, _c = engine.unwrap(core["receiver"])
            row["receiver"] = {"origin": r_origin,
                               "unknown_reason": r_reason}
    if atom == "SEARCH":
        triple = legacy.out.get(id(resolve(script, site)))
        row["legacy_search"] = None if triple is None else {
            "linkage": triple[0], "source_locations": triple[1],
            "via": triple[2]}
    return row


def _summary(rows, errors, total):
    applicable = [r for r in rows if r["applicable"]]
    by_origin = collections.Counter(r["origin"] for r in applicable)
    by_reason = collections.Counter(r["unknown_reason"] for r in applicable
                                    if r["origin"] == "unknown")
    matrix = collections.Counter((r["atom_type"], r["origin"])
                                 for r in applicable)
    search = [r for r in rows if r["atom_type"] == "SEARCH"]
    return {
        "schema_version": 1,
        "rows": len(rows), "input_rows": total,
        "key_check": {"records": len(rows),
                      "unique_path_site_atom": len(
                          {(r["path"], r["site"], r["atom_type"])
                           for r in rows}),
                      "applicable": len(applicable),
                      "not_applicable": len(rows) - len(applicable)},
        "by_origin": dict(sorted(by_origin.items())),
        "unknown_by_reason": dict(sorted(by_reason.items())),
        "by_atom_origin": {"|".join(k): v for k, v in sorted(matrix.items())},
        "legacy_search_rows": len(search),
        "legacy_recomputed": sum(1 for r in search
                                 if r.get("legacy_search")),
        "errors": errors}


def run_targets(db, out, expect_zip=DEFAULT_BUILD_ZIP_HASH):
    """返回退出码；产物=semantics-targets.jsonl + coverage 摘要。"""
    rows, meta, failed = load_rows(db, None, expect_zip)
    if failed:
        return 2, failed if isinstance(failed, str) else failed[0]
    secrets = [(str(db), "<db>")]
    out_rows, errors = [], []
    for path, kind, status, sha, blob in rows:
        try:
            script = json.loads(blob)
            if not isinstance(script, dict):
                raise ValueError("script_not_object")
            records = _records(script)
            ctx = build_context(script)
            engine = Engine(script, ctx["entries_of"])
            legacy = LegacySearch()
            for fname in (script.get("functions") or {}):
                scan_function(engine, legacy, script, fname)
            out_rows.extend(_row(script, r, engine, legacy)
                            for r in records)
        except Exception as exc:  # 逐卡隔离：失败卡零行继续，结尾 exit 1
            errors.append({"path": path,
                           "error": sanitize(f"{type(exc).__name__}: {exc}",
                                             secrets)})
    out_rows.sort(key=lambda r: (r["path"], r["site"] or "", r["atom_type"]))
    keys = [(r["path"], r["site"], r["atom_type"]) for r in out_rows]
    assert len(set(keys)) == len(keys), "主键 (path,site,atom_type) 不唯一"
    out = pathlib.Path(out)
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "semantics-targets.jsonl", "w", encoding="utf-8",
              newline="\n") as stream:
        for row in out_rows:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    coverage = _summary(out_rows, errors, len(rows))
    (out / "semantics-targets-coverage.json").write_text(
        json.dumps(coverage, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8")
    print(f"targets rows={len(out_rows)} errors={len(errors)}")
    return (1 if errors else 0), None
