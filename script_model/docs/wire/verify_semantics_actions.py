"""Independent step-3 action-refinement verification. 零生产导入。

自行声明槽位表（与冻结 v7 对照证据字段同槽位）；从冻结 v7 atoms 取请求
键域与 function/*_expr 基准；逐行在源 AST 上独立重算维度全字段（三态，
判据仅根节点 ConstRef）；请求 path 须在源库、实际回查键集=完整请求集；
存在实参的 ptr 全量 RFC6901 回查且与 v7 对照字段相等；coverage 从产物
独立重算比对。replay() 为可小夹具单测核心；池级数字仅置于全池 verify。
"""
import argparse
import collections
import json
import pathlib
import sqlite3

DIMS = {
    "SEND_TO_DECK": (("sequence", 2, "sequence_expr"),),
    "BANISH": (("position", 1, "pos_expr"),),
    "SPECIAL_SUMMON": (("position", 6, "position_expr"),
                       ("summon_type", 1, "summon_type_expr")),
    "SPECIAL_SUMMON_STEP": (("position", 6, "position_expr"),
                            ("summon_type", 1, "summon_type_expr")),
}
API = {"SEND_TO_DECK": "SendtoDeck", "BANISH": "Remove",
       "SPECIAL_SUMMON": "SpecialSummon",
       "SPECIAL_SUMMON_STEP": "SpecialSummonStep"}


def resolve(doc, pointer):
    node = doc
    for token in pointer.split("/")[1:]:
        token = token.replace("~1", "/").replace("~0", "~")
        node = node[int(token)] if isinstance(node, list) else node[token]
    return node


def dimension(script, site, atom_type):
    """镜像三态判据：返回 ({dim: state}, {dim: 根节点类型})。"""
    node = resolve(script, site)
    api = API[atom_type]
    if isinstance(node, dict) and node.get("node") == "Call":
        callee = node.get("callee") or {}
        if callee.get("node") != "Field" \
                or (callee.get("obj") or {}).get("id") != "Duel" \
                or callee.get("name") != api:
            raise ValueError(f"call_shape {atom_type}")
    elif not (isinstance(node, dict) and node.get("node") == "Invoke"
              and (node.get("obj") or {}).get("id") == "Duel"
              and node.get("method") == api):
        raise ValueError(f"call_shape {atom_type}")
    args = node.get("args")
    if not isinstance(args, list):
        raise ValueError(f"args_not_list {atom_type}")
    states, kinds = {}, {}
    for name, idx, _expr in DIMS[atom_type]:
        arg = args[idx] if idx < len(args) else None
        kinds[name] = arg.get("node") if isinstance(arg, dict) else None
        if arg is None:
            states[name] = {"value": None, "ptr": None, "lit": "missing"}
        elif isinstance(arg, dict) and arg.get("node") == "ConstRef" \
                and isinstance(arg.get("name"), str) and arg.get("name"):
            states[name] = {"value": arg["name"],
                            "ptr": f"{site}/args/{idx}", "lit": "const"}
        else:
            states[name] = {"value": None, "ptr": f"{site}/args/{idx}",
                            "lit": "non_literal"}
    return states, kinds


def replay(rows, v7_by_key, db, scripts=None):
    """核验核心（可小夹具）：返回 {键: 重算结果}；断言完整性。"""
    full = set(v7_by_key)
    row_by_key = {(r["path"], r["site"], r["atom_type"]): r for r in rows}
    assert len(row_by_key) == len(rows), "主键重复"
    assert set(row_by_key) == full, "键域与冻结 v7 不等（漏行/多行）"
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        db_paths = {p for (p,) in conn.execute("SELECT path FROM v2_script")}
        absent = sorted({p for p, _s, _a in full if p not in db_paths})
        assert not absent, f"源库缺脚本 {absent[:5]}"
        blobs = dict(conn.execute("SELECT path, json FROM v2_script"))
    finally:
        conn.close()
    cache, checked, kinds_by_key = {}, set(), {}
    for (path, site, atom), row in sorted(row_by_key.items()):
        checked.add((path, site, atom))
        base = v7_by_key[(path, site, atom)]
        assert row["function"] == base["function"], f"function 不符 {path}"
        script = cache.setdefault(path, json.loads(blobs[path]))
        if atom not in DIMS:
            assert row["applicable"] is False and row["dimensions"] == {}, \
                f"无维族行形态 {path}"
            continue
        assert row["applicable"] is True, f"适用行标记 {path}"
        states, kinds = dimension(script, site, atom)
        assert row["dimensions"] == states, f"维度重算不符 {path} {site}"
        kinds_by_key[(path, site, atom)] = kinds
        for name, _idx, expr in DIMS[atom]:
            st = states[name]
            want = base.get(expr)
            if st["lit"] == "missing":
                assert st["ptr"] is None and want is None, \
                    f"missing 指针 {path}"
            else:
                assert st["ptr"] == want, \
                    f"ptr 与 v7 对照字段不符 {path} {name}"
                resolve(script, st["ptr"])  # RFC6901 回查
    assert checked == full, "回查键集不完整"
    return row_by_key, kinds_by_key


def retally(rows, kinds_by_key):
    by_family = collections.Counter(r["atom_type"] for r in rows)
    dims, instances = {}, 0
    for r in rows:
        if not r["applicable"]:
            continue
        key = (r["path"], r["site"], r["atom_type"])
        kinds = kinds_by_key[key]
        for name, st in r["dimensions"].items():
            slot = dims.setdefault(r["atom_type"], {}).setdefault(name, {
                "rows": 0, "states": {"const": 0, "non_literal": 0,
                                      "missing": 0},
                "const_names": collections.Counter(),
                "non_const_nodes": collections.Counter()})
            slot["rows"] += 1
            slot["states"][st["lit"]] += 1
            instances += 1
            if st["lit"] == "const":
                slot["const_names"][st["value"]] += 1
            else:
                slot["non_const_nodes"][kinds[name] or "unknown"] += 1
    dims = {f: {n: {"rows": s["rows"],
                    "states": dict(sorted(s["states"].items())),
                    "const_names": dict(sorted(s["const_names"].items())),
                    "non_const_nodes": dict(sorted(
                        s["non_const_nodes"].items()))}
                 for n, s in sorted(dd.items())}
            for f, dd in sorted(dims.items())}
    return dict(sorted(by_family.items())), dims, instances


def verify(art, repeat, v7, db, report):
    art, v7 = pathlib.Path(art), pathlib.Path(v7)
    for name in ("semantics-actions.jsonl", "semantics-actions-coverage.json"):
        assert (art / name).read_bytes() == \
            (pathlib.Path(repeat) / name).read_bytes(), f"双跑不一致 {name}"
    rows = [json.loads(l) for l in (art / "semantics-actions.jsonl")
            .read_text(encoding="utf-8").splitlines()]
    coverage = json.loads((art / "semantics-actions-coverage.json")
                          .read_text(encoding="utf-8"))
    v7_by_key = {(r["path"], r["site"], r["atom_type"]): r for r in
                 (json.loads(l) for l in (v7 / "atoms.jsonl")
                  .read_text(encoding="utf-8").splitlines())}
    _rows, kinds_by_key = replay(rows, v7_by_key, db)
    assert len(rows) == 23162
    assert coverage["key_check"] == {
        "records": 23162, "unique_path_site_atom": 23162,
        "applicable": 8629, "not_applicable": 14533}
    assert coverage["dimension_instances"] == 14534
    by_family, dims, instances = retally(rows, kinds_by_key)
    assert coverage["by_family"] == by_family
    assert coverage["dimensions"] == dims, "coverage 维度重算不符"
    assert coverage["dimension_instances"] == instances
    expect = {("SEND_TO_DECK", "sequence"): (937, 17, 0),
              ("BANISH", "position"): (1682, 88, 0),
              ("SPECIAL_SUMMON", "position"): (5027, 21, 0),
              ("SPECIAL_SUMMON", "summon_type"): (448, 4600, 0),
              ("SPECIAL_SUMMON_STEP", "position"): (849, 8, 0),
              ("SPECIAL_SUMMON_STEP", "summon_type"): (23, 834, 0)}
    for (fam, name), (c, nl, m) in expect.items():
        got = dims[fam][name]["states"]
        assert (got["const"], got["non_literal"], got["missing"]) == \
            (c, nl, m), f"分布基线 {fam}/{name}"
        assert dims[fam][name]["rows"] == c + nl + m
    result = {"rows": len(rows), "applicable": 8629, "instances": 14534,
              "families": by_family, "determinism": "passed",
              "mirror": "passed", "ptr_vs_v7": "passed"}
    pathlib.Path(report).write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8")
    return result


if __name__ == "__main__":
    root = pathlib.Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--art", type=pathlib.Path,
                        default=root / "semantics-actions")
    parser.add_argument("--repeat", type=pathlib.Path,
                        default=root / "semantics-actions_repeat")
    parser.add_argument("--v7", type=pathlib.Path,
                        default=root / "export_v7")
    parser.add_argument("--db", type=pathlib.Path,
                        default=pathlib.Path("script_model/_out/v2.sqlite3"))
    parser.add_argument("--report", type=pathlib.Path,
                        default=root / "semantics-actions-verification.json")
    args = parser.parse_args()
    out = verify(args.art, args.repeat, args.v7, args.db, args.report)
    print(json.dumps({k: out[k] for k in ("rows", "applicable", "instances")},
                     ensure_ascii=False))
