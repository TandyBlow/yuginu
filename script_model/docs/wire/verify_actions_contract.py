"""Step-3 产物契约（零生产导入）——行/coverage/v7 基准的结构与账目。

固定 schema：行顶层键集、适用行维键序、维状态键集与三态取值类型；
coverage 顶层键集、schema_version、元数据（build hash/build_complete/
input_rows 由源库核对）、key_check、by_family、维实例数与三维分账；
非 ConstRef 根节点账（non_const_nodes）只允许累计 non_literal——missing
没有根节点。三层闭合：sum(states)=rows、sum(const_names)=const、
sum(non_const_nodes)=non_literal。v7 基准按原始行数+身份唯一性装载，
对照字段须先存在再比较（见 verify_semantics_actions.replay）。
"""
import collections
import json
import pathlib
import sqlite3

from verify_actions_mirror import DIMS

ROW_KEYS = frozenset(("path", "site", "atom_type", "function", "applicable",
                      "dimensions"))
COV_KEYS = frozenset(("schema_version", "build_zip_hash", "input_rows",
                      "rows", "key_check", "by_family",
                      "dimension_instances", "dimensions", "errors"))
KEY_KEYS = frozenset(("records", "unique_path_site_atom", "applicable",
                      "not_applicable"))
STATE_KEYS = frozenset(("const", "non_literal", "missing"))
SLOT_KEYS = frozenset(("rows", "states", "const_names", "non_const_nodes"))
NO_DIM = frozenset(("DESTROY", "DRAW", "LP_DAMAGE", "LP_RECOVER", "SEARCH",
                    "SEND_TO_GY", "SEND_TO_HAND", "SPECIAL_SUMMON_COMPLETE"))
FAMILIES = frozenset(DIMS) | NO_DIM
EXPRS = {"SEND_TO_DECK": {"sequence": "sequence_expr"},
         "BANISH": {"position": "pos_expr"},
         "SPECIAL_SUMMON": {"position": "position_expr",
                            "summon_type": "summon_type_expr"},
         "SPECIAL_SUMMON_STEP": {"position": "position_expr",
                                 "summon_type": "summon_type_expr"}}


def load_v7(path):
    """v7 atoms：原始行数与身份唯一性；返回 (原始行, 键索引)。"""
    text = pathlib.Path(path).read_text(encoding="utf-8")
    lines = text.splitlines()
    assert lines, "v7 基准为空"
    raw = []
    for lineno, line in enumerate(lines, 1):
        assert line.strip(), f"v7 空行 {lineno}"
        raw.append(json.loads(line))
    by_key = {}
    for row in raw:
        for field in ("path", "site", "atom_type", "function"):
            assert isinstance(row.get(field), str) and row[field], \
                f"v7 缺身份字段 {field}"
        key = (row["path"], row["site"], row["atom_type"])
        assert key not in by_key, f"v7 重复身份行 {key}"
        by_key[key] = row
    assert len(by_key) == len(raw), "v7 行数与唯一身份数不等"
    return raw, by_key


def db_facts(db):
    """源库事实：meta 与脚本行数（元数据核对的唯一依据）。"""
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        meta = dict(conn.execute("SELECT key, value FROM meta"))
        count = conn.execute("SELECT count(*) FROM v2_script").fetchone()[0]
    finally:
        conn.close()
    return meta, count


def check_row(row):
    """单行契约：固定键集、族/维声明、三态形态。"""
    assert set(row) == ROW_KEYS, f"行字段集不符 {row.get('path')}"
    assert isinstance(row["path"], str) and row["path"], "行 path"
    assert isinstance(row["function"], str) and row["function"], "行 function"
    assert isinstance(row["site"], str) and row["site"].startswith("/"), \
        f"行 site 非指针 {row['path']}"
    assert row["atom_type"] in FAMILIES, f"未知族 {row['atom_type']}"
    assert type(row["applicable"]) is bool, "applicable 非布尔"
    dims = row["dimensions"]
    assert isinstance(dims, dict), "dimensions 非映射"
    declared = DIMS.get(row["atom_type"])
    if declared is None:
        assert row["applicable"] is False and dims == {}, \
            f"无维族行形态 {row['path']}"
        return
    assert row["applicable"] is True, f"适用行标记 {row['path']}"
    assert list(dims) == [name for name, _idx in declared], \
        f"维键序不符 {row['path']}"
    for name, st in dims.items():
        assert set(st) == {"value", "ptr", "lit"}, "维状态键集"
        assert st["lit"] in STATE_KEYS, "三态标签"
        if st["lit"] == "const":
            assert isinstance(st["value"], str) and st["value"], "const 值"
            assert isinstance(st["ptr"], str) and st["ptr"], "const 指针"
        elif st["lit"] == "non_literal":
            assert st["value"] is None, "non_literal 值须为 null"
            assert isinstance(st["ptr"], str) and st["ptr"], \
                "non_literal 指针"
        else:
            assert st["value"] is None and st["ptr"] is None, \
                "missing 不得有指针"


def retally(rows, kinds_by_key):
    """从产物行独立重算族/维账，并闭合三维分账。"""
    by_family = collections.Counter(r["atom_type"] for r in rows)
    dims, instances = {}, 0
    for row in rows:
        if not row["applicable"]:
            continue
        key = (row["path"], row["site"], row["atom_type"])
        kinds = kinds_by_key[key]
        for name, st in row["dimensions"].items():
            slot = dims.setdefault(row["atom_type"], {}).setdefault(name, {
                "rows": 0, "states": {s: 0 for s in STATE_KEYS},
                "const_names": collections.Counter(),
                "non_const_nodes": collections.Counter()})
            slot["rows"] += 1
            slot["states"][st["lit"]] += 1
            instances += 1
            if st["lit"] == "const":
                slot["const_names"][st["value"]] += 1
            elif st["lit"] == "non_literal":
                slot["non_const_nodes"][kinds[name]] += 1
    for fam, dd in dims.items():
        for name, slot in dd.items():
            states = slot["states"]
            assert sum(states.values()) == slot["rows"], \
                f"三维分账=rows 不闭合 {fam}/{name}"
            assert sum(slot["const_names"].values()) == states["const"], \
                f"const_names=const 不闭合 {fam}/{name}"
            assert sum(slot["non_const_nodes"].values()) == \
                states["non_literal"], \
                f"non_const_nodes=non_literal 不闭合 {fam}/{name}"
    dims = {fam: {name: {"rows": slot["rows"],
                         "states": dict(sorted(slot["states"].items())),
                         "const_names": dict(sorted(
                             slot["const_names"].items())),
                         "non_const_nodes": dict(sorted(
                             slot["non_const_nodes"].items()))}
                  for name, slot in sorted(dd.items())}
            for fam, dd in sorted(dims.items())}
    return dict(sorted(by_family.items())), dims, instances


def check_coverage(coverage, rows, meta, db_rows, by_family, dims,
                   instances):
    """coverage 契约：schema、源库元数据、三层账目、零错误。"""
    assert set(coverage) == COV_KEYS, "coverage 字段集不符"
    assert coverage["schema_version"] == 1, "schema_version"
    assert str(meta.get("build_complete")) == "1", "源库构建未完成"
    assert coverage["build_zip_hash"] == meta.get("build_zip_hash"), \
        "build_zip_hash 与源库不符"
    assert coverage["input_rows"] == db_rows, "input_rows 与源库行数不符"
    unique = {(r["path"], r["site"], r["atom_type"]) for r in rows}
    applicable = sum(1 for r in rows if r["applicable"])
    assert set(coverage["key_check"]) == KEY_KEYS, "key_check 键集"
    assert coverage["key_check"] == {
        "records": len(rows), "unique_path_site_atom": len(unique),
        "applicable": applicable,
        "not_applicable": len(rows) - applicable}, "key_check 账目"
    assert coverage["rows"] == len(rows) == sum(by_family.values()), "rows"
    assert coverage["by_family"] == by_family, "by_family 重算不符"
    assert coverage["dimension_instances"] == instances, "维实例数不符"
    assert coverage["dimensions"] == dims, "coverage 维度重算不符"
    assert coverage["errors"] == [], "零错误交付须 errors=[]"
    for fam, dd in dims.items():
        assert set(dd) == {name for name, _idx in DIMS[fam]}, \
            f"族维声明不符 {fam}"
        for name, slot in dd.items():
            assert set(slot) == SLOT_KEYS, f"维统计键集 {fam}/{name}"
            assert set(slot["states"]) == STATE_KEYS, "三态键集"
