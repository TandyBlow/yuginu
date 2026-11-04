# -*- coding: utf-8 -*-
"""wire.targets_run — S2 驱动：semantics-targets.jsonl + coverage（旁路）。

行身份与 S1 相同 (path, site, atom_type)，覆盖全部 23,162 记录键；八个
适用族按族槽分类；DRAW/LP_DAMAGE/LP_RECOVER/SPECIAL_SUMMON_COMPLETE 记
not_applicable（不计 unknown）；缺参记 unknown(missing_argument)。
R1 闸门：每函数 Engine+Gates（循环变量/循环重绑/闭包参数·捕获写），
Duel 命名空间遮蔽在分类器内判定。R2 证据：Engine 每函数、事件按绑定名
记账、使用点快照（scan_function 内 prov 配对绑定名）。R4 原子化：单卡
行先完整构建、成功后才入总表——失败卡零行，其他卡继续。
"""
import collections
import json
import pathlib

from .attribution import build_context
from .chains import resolve
from .gate import DEFAULT_BUILD_ZIP_HASH, load_rows, sanitize
from .legacy_search import LegacySearch
from .semantics import _records
from .targets import ENGINE_VALUE_APIS, Engine, FAMILY_APIS, \
    FAMILY_TARGET_SLOTS
from .summon_structure import nodes
from .targets_gates import Gates
from .treewalk import duel_calls
from .walk import UNKNOWN, visit as _visit
from .walk import escape


def _pair_names(node, out):
    """静态配对：RHS 节点 id → Name 目标名（与 walk 配对同口径）。"""
    if isinstance(node, dict):
        if node.get("node") in ("LocalAssign", "Assign"):
            vals = node.get("values") or []
            for i, t in enumerate(node.get("targets") or []):
                if isinstance(t, dict) and t.get("node") == "Name" \
                        and i < len(vals) and isinstance(vals[i], dict):
                    out[id(vals[i])] = t["id"]
        for v in node.values():
            _pair_names(v, out)
    elif isinstance(node, list):
        for v in node:
            _pair_names(v, out)


def scan_function(engine, legacy, script, fname):
    """walk.visit 驱动单函数：目标族实参使用点求值 + legacy 复算。"""
    fndef = (script.get("functions") or {})[fname]
    body = fndef.get("body")
    pairing = {}
    _pair_names(body, pairing)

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
            engine.targets[id(node)] = {"missing": True} if arg is None \
                else engine.use(arg, bindings)

    def prov(value, bindings):
        paired = pairing.get(id(value))
        at_ptr = engine.ptr(value)
        d = engine.classify(value, bindings, name=paired, scope=id(bindings),
                            at_ptr=at_ptr)
        if d is None:
            return UNKNOWN
        if isinstance(value, dict) and value.get("node") == "Name" \
                and d.get("kind") not in (None, "unknown"):
            alias = engine.desc(("alias", id(d), value.get("id")),
                                kind="alias", base=d, op="alias",
                                src_name=value.get("id"))
            view = engine._self_view(
                alias, at_ptr)  # U04：创建时点冻结来源证明
            engine._record(alias, paired, id(bindings), view, at_ptr)
            return alias
        return d

    _visit(body, {}, cb, prov)
    legacy.scan(script, fname)


def _row(script, record, engines, legacy):
    site, atom = record.get("site"), record["atom_type"]
    base = {"path": record.get("path"), "site": site, "atom_type": atom,
            "function": record.get("function")}
    if atom not in FAMILY_TARGET_SLOTS:
        return {**base, "applicable": False, "origin": None,
                "unknown_reason": "not_applicable"}
    engine = engines[record["function"]]
    node = resolve(script, site)
    info = engine.targets.get(id(node))
    if info is None:
        return {**base, "applicable": True, "origin": "unknown",
                "unknown_reason": "unclassified_call"}
    if info.get("missing"):
        return {**base, "applicable": True, "origin": "unknown",
                "unknown_reason": "missing_argument", "target_ptr": None}
    row = {**base, "applicable": True, "origin": info["origin"],
           "unknown_reason": info["reason"],
           "target_ptr": f"{site}/args/{FAMILY_TARGET_SLOTS[atom]}",
           "derivations": info["derivations"]}
    if info["origin"] == "select":
        row["source_locations"] = info["locations"]
        row["witnesses"] = info["witnesses"]
    if info["origin"] == "handler_param":
        row["param_index"] = info["param_index"]
        row["entry"] = [list(e) for e in
                        (engine.entries.get(info["function"]) or [])]
    if info["origin"] == "engine_value":
        row["engine_api"] = info["engine_api"]
        row["witnesses"] = info["witnesses"]
        if info.get("receiver") is not None:
            row["receiver"] = info["receiver"]
    if atom == "SEARCH":
        triple = legacy.out.get(id(node))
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
        "schema_version": 2,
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
            id2ptr = {id(n): p for p, n in nodes(script, "")}
            engines, legacy = {}, LegacySearch()
            for fname, fndef in (script.get("functions") or {}).items():
                engine = Engine(fname, list(fndef.get("params") or []),
                                ctx["entries_of"], id2ptr,
                                Gates(fndef.get("body"),
                                      f"/functions/{escape(fname)}/body"))
                scan_function(engine, legacy, script, fname)
                engines[fname] = engine
            card_rows = [_row(script, r, engines, legacy) for r in records]
            out_rows.extend(card_rows)  # R4：整卡构建成功后才入总表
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
