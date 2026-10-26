"""Independent step-3 action-refinement verification. 零生产导入。

核验面：产物与双跑逐字节一致；行契约（固定键集/适用行维键序/三态形态）
与 coverage 契约（schema、源库元数据、三层账目闭合、零错误 errors=[]）；
冻结 v7 基准按原始行数与身份唯一性装载，逐键对 function 与 *_expr
（先断言字段存在再比较值）；全部行（含无维族）先过身份闸——site 指针
形态、函数段 RFC6901 解码后与 function 相符、解析节点为本族 Duel 调用
且 args 为列表（无维行同闸）；有维行在源 AST 上按独立镜像重算
全字段（结构损坏与合法三态分开，坏 ConstRef/原始 null 明确拒收），
存在实参的 ptr 全量回查。coverage 从产物独立重算比对。
replay()/verify_core() 为可小夹具单测核心；池级计数与六组 census 基线
只在 verify()。
"""
import argparse
import json
import pathlib
import sqlite3

from verify_actions_contract import (EXPRS, check_coverage, check_row,
                                     db_facts, load_v7, retally)
from verify_actions_mirror import DIMS, dimension, identity, resolve

ARTIFACTS = ("semantics-actions.jsonl", "semantics-actions-coverage.json")
CENSUS = {("SEND_TO_DECK", "sequence"): (937, 17, 0),
          ("BANISH", "position"): (1682, 88, 0),
          ("SPECIAL_SUMMON", "position"): (5027, 21, 0),
          ("SPECIAL_SUMMON", "summon_type"): (448, 4600, 0),
          ("SPECIAL_SUMMON_STEP", "position"): (849, 8, 0),
          ("SPECIAL_SUMMON_STEP", "summon_type"): (23, 834, 0)}


def _jsonl(path):
    return [json.loads(line) for line in
            pathlib.Path(path).read_text(encoding="utf-8").splitlines()]


def replay(rows, v7_by_key, db):
    """核验核心（可小夹具）：返回 (行索引, 维根节点类型)；断言完整性。"""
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
    for key in sorted(row_by_key):
        row = row_by_key[key]
        checked.add(key)
        base = v7_by_key[key]
        assert row["function"] == base["function"], f"function 不符 {row['path']}"
        script = cache.setdefault(row["path"],
                                  json.loads(blobs[row["path"]]))
        atom = row["atom_type"]
        identity(script, row["site"], row["function"], atom)  # 全部行
        if atom not in DIMS:
            continue
        states, kinds = dimension(script, row["site"], atom)
        assert row["dimensions"] == states, \
            f"维度重算不符 {row['path']} {row['site']}"
        kinds_by_key[key] = kinds
        for name, _idx in DIMS[atom]:
            state = states[name]
            expr = EXPRS[atom][name]
            assert expr in base, f"v7 缺对照字段 {expr} {row['path']}"
            want = base[expr]
            if state["lit"] == "missing":
                assert state["ptr"] is None and want is None, \
                    f"missing 指针 {row['path']}"
            else:
                assert state["ptr"] == want, \
                    f"ptr 与 v7 对照字段不符 {row['path']} {name}"
                resolve(script, state["ptr"])  # RFC6901 回查
    assert checked == full, "回查键集不完整"
    return row_by_key, kinds_by_key


def verify_core(art, repeat, v7, db):
    """全量契约核验（小夹具可复用），不含池级基线数字。"""
    art, repeat, v7 = pathlib.Path(art), pathlib.Path(repeat), \
        pathlib.Path(v7)
    for name in ARTIFACTS:
        assert (art / name).read_bytes() == \
            (repeat / name).read_bytes(), f"双跑不一致 {name}"
    rows = _jsonl(art / ARTIFACTS[0])
    coverage = json.loads((art / ARTIFACTS[1]).read_text(encoding="utf-8"))
    v7_rows, v7_by_key = load_v7(v7 / "atoms.jsonl")
    assert len(v7_rows) == len(rows), "v7 与产物行数不等"
    for row in rows:
        check_row(row)
    _row_by_key, kinds_by_key = replay(rows, v7_by_key, db)
    by_family, dims, instances = retally(rows, kinds_by_key)
    meta, db_rows = db_facts(db)
    check_coverage(coverage, rows, meta, db_rows, by_family, dims, instances)
    applicable = sum(1 for r in rows if r["applicable"])
    return {"rows": len(rows), "applicable": applicable,
            "not_applicable": len(rows) - applicable,
            "instances": instances, "families": by_family,
            "dimensions": dims}


def verify(art, repeat, v7, db, report):
    """池级验收：契约核验 + 记录/维数/六组 census 基线。"""
    out = verify_core(art, repeat, v7, db)
    assert (out["rows"], out["applicable"]) == (23162, 8629), "池级记录基线"
    assert (out["not_applicable"], out["instances"]) == (14533, 14534), \
        "池级维基线"
    for (fam, name), (const, non_literal, missing) in CENSUS.items():
        slot = out["dimensions"][fam][name]
        got = slot["states"]
        assert (got["const"], got["non_literal"], got["missing"]) == \
            (const, non_literal, missing), f"分布基线 {fam}/{name}"
        assert slot["rows"] == const + non_literal + missing
    result = {"rows": out["rows"], "applicable": out["applicable"],
              "instances": out["instances"],
              "families": dict(out["families"]),
              "determinism": "passed", "contract": "passed",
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
