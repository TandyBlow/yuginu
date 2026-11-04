# -*- coding: utf-8 -*-
"""wire.actions_run — step-3 驱动：semantics-actions.jsonl + coverage（旁路）。

行键 (path,site,atom_type) 与 v7 atoms 1:1（含八个无维族行，
applicable=false、dimensions={}）；同 site 的 SEARCH/SEND_TO_HAND 分别
保留。生产输入仅为 script DB（gate.load_rows 同链），经 _records 同源
取候选记录与 site，在本卡 AST 上解析实参；不读 v7、旁路冻结产物或探测
JSON。逐脚本在局部完整构建行与统计包，成功后一次提交——卡内后续记录
失败时该脚本零行、零成功统计，仅留错误账，健康脚本继续；退出码
0=零脚本错误、1=交付健康部分并有错误账、2=池级闸门拒绝零产物。
全部行（含无维族）先过 actions.identity 身份闸：site 须为 functions 下
指针、函数段 RFC6901 解码后与 function 一致且可解析、解析节点为本族
Duel.<API> 的 Call/Invoke、args 为列表；无维行不据此推导参数。
coverage：schema_version=1、build_zip_hash、input_rows、rows、
key_check、by_family、dimension_instances、dimensions（族→维：rows、
states{const,non_literal,missing}、const_names、non_const_nodes——后者
只计 non_literal 的根节点类型，missing 无根节点）、errors（按脚本 path
记账并清洗路径，无时间字段）；重跑逐字节一致。
"""
import collections
import json
import pathlib

from .actions import DIMENSIONS, dimension_states, identity
from .gate import DEFAULT_BUILD_ZIP_HASH, load_rows, sanitize
from .semantics import _records

_STATES = ("const", "non_literal", "missing")


def _script_tally(rows, kinds_by_row):
    """单脚本统计包（含 by_family），从已构建行与节点类型折叠。"""
    by_family = collections.Counter(r["atom_type"] for r in rows)
    dims, instances = {}, 0
    for r, kinds in zip((r for r in rows if r["applicable"]),
                        kinds_by_row):
        for name, st in r["dimensions"].items():
            slot = dims.setdefault(r["atom_type"], {}).setdefault(name, {
                "rows": 0, "states": {s: 0 for s in _STATES},
                "const_names": collections.Counter(),
                "non_const_nodes": collections.Counter()})
            slot["rows"] += 1
            slot["states"][st["lit"]] += 1
            instances += 1
            if st["lit"] == "const":
                slot["const_names"][st["value"]] += 1
            elif st["lit"] == "non_literal":
                # missing 无根节点，不得计入 non_const_nodes
                slot["non_const_nodes"][kinds[name]] += 1
    return {"by_family": by_family, "dimensions": dims,
            "dimension_instances": instances}


def run_actions(db, out, expect_zip=DEFAULT_BUILD_ZIP_HASH):
    """返回退出码；产物=semantics-actions.jsonl + coverage 摘要。"""
    rows, meta, failed = load_rows(db, None, expect_zip)
    if failed:
        return 2, failed if isinstance(failed, str) else failed[0]
    secrets = [(str(db), "<db>")]
    out_rows, errors = [], []
    by_family = collections.Counter()
    dims, instances = {}, 0
    for path, kind, status, sha, blob in rows:
        try:
            script = json.loads(blob)
            if not isinstance(script, dict):
                raise ValueError("script_not_object")
            records = _records(script)
            card_rows, kinds_all = [], []
            for record in records:
                site, atom = record.get("site"), record["atom_type"]
                identity(script, site, record.get("function"), atom)
                if atom in DIMENSIONS:
                    states, kinds = dimension_states(script, site, atom)
                    card_rows.append({"path": path, "site": site,
                                      "atom_type": atom,
                                      "function": record.get("function"),
                                      "applicable": True,
                                      "dimensions": states})
                    kinds_all.append(kinds)
                else:
                    card_rows.append({"path": path, "site": site,
                                      "atom_type": atom,
                                      "function": record.get("function"),
                                      "applicable": False,
                                      "dimensions": {}})
            stat = _script_tally(card_rows, kinds_all)
            out_rows.extend(card_rows)  # 整脚本构建成功后才入总表
            by_family.update(stat["by_family"])
            instances += stat["dimension_instances"]
            for fam, dd in stat["dimensions"].items():
                for name, slot in dd.items():
                    dst = dims.setdefault(fam, {}).setdefault(name, {
                        "rows": 0, "states": {s: 0 for s in _STATES},
                        "const_names": collections.Counter(),
                        "non_const_nodes": collections.Counter()})
                    dst["rows"] += slot["rows"]
                    for s in _STATES:
                        dst["states"][s] += slot["states"][s]
                    dst["const_names"].update(slot["const_names"])
                    dst["non_const_nodes"].update(slot["non_const_nodes"])
        except Exception as exc:  # 逐脚本隔离：失败卡零行继续，结尾 exit 1
            errors.append({"path": path,
                           "error": sanitize(f"{type(exc).__name__}: {exc}",
                                             secrets)})
    out_rows.sort(key=lambda r: (r["path"], r["site"] or "",
                                 r["atom_type"]))
    keys = [(r["path"], r["site"], r["atom_type"]) for r in out_rows]
    assert len(set(keys)) == len(keys), "主键 (path,site,atom_type) 不唯一"
    out = pathlib.Path(out)
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "semantics-actions.jsonl", "w", encoding="utf-8",
              newline="\n") as stream:
        for row in out_rows:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    coverage = {
        "schema_version": 1,
        "build_zip_hash": meta.get("build_zip_hash"),
        "input_rows": len(rows), "rows": len(out_rows),
        "key_check": {"records": len(out_rows),
                      "unique_path_site_atom": len(set(keys)),
                      "applicable": sum(1 for r in out_rows
                                        if r["applicable"]),
                      "not_applicable": sum(1 for r in out_rows
                                            if not r["applicable"])},
        "by_family": dict(sorted(by_family.items())),
        "dimension_instances": instances,
        "dimensions": {
            fam: {name: {"rows": slot["rows"],
                         "states": dict(sorted(slot["states"].items())),
                         "const_names": dict(sorted(
                             slot["const_names"].items())),
                         "non_const_nodes": dict(sorted(
                             slot["non_const_nodes"].items()))}
                  for name, slot in sorted(dd.items())}
            for fam, dd in sorted(dims.items())},
        "errors": errors}
    (out / "semantics-actions-coverage.json").write_text(
        json.dumps(coverage, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8")
    print(f"actions rows={len(out_rows)} errors={len(errors)}")
    return (1 if errors else 0), None
