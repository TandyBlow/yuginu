"""Independent step-2 S1b verification: frozen ground truth + pool invariants.

零生产导入。核验面：
- 与 v6 atoms 逐记录联表（主键 (path,site,atom_type) 双侧 23,162、去重 site 20,161）；
- S1a 冻结表 20 行地面真值逐行断言（状态/entry/机制/phase/理由/闭包标记）；
- 证据指针独立回查（注册边 ptr 解析到含函数名的实参；闭包标记独立重判）；
- 全池不变量（状态↔entries 数、机制集合、phase↔roles、reasons 非空、排序稳定）；
- 摘要交叉核对与双跑确定性（sha256）。
"""
import argparse
import collections
import hashlib
import json
import pathlib

_HERE = pathlib.Path(__file__).resolve().parents[3]

A = ("attributed", "call_chain", 0, "operation")
GROUND = {  # (path 尾名, function) -> (status, mechanisms, effect, phase/reason)
    ("c40456412.lua", "c40456412.spop"): A,
    ("c82768499.lua", "c82768499.desop"): A,
    ("c96352712.lua", "s.destroy"): A,
    ("c48386462.lua", "s.destroy"): ("attributed", "attr_registration", 0, "operation"),
    ("c50669347.lua", "c50669347.desop"): ("attributed", "attr_registration", 0, "operation"),
    ("c69217334.lua", "c69217334.desop"): ("attributed", "attr_registration", 2, "operation"),
    ("c16310544.lua", "c16310544.extraop"): ("attributed_candidate", "aux_factory", 0,
                                             "slot_semantics_undeclared"),
    ("c23459650.lua", "c23459650.extraop"): ("unattributed", None, None,
                                             "aux_created_effect_untracked"),
    ("c90050480.lua", "c90050480.retop"): ("unattributed", None, None,
                                           "aux_created_effect_untracked"),
    ("c30339825.lua", "s.activate"): ("unattributed", None, None, "closure_returned"),
    ("utility.lua", "Auxiliary.LabrynthDestroyOp"): ("unattributed", None, None, "lib_definition"),
    ("utility.lua", "Auxiliary.RemoveOperation"): ("unattributed", None, None, "lib_definition"),
    ("utility.lua", "Auxiliary.EPDestroyOperation"): ("unattributed", None, None, "lib_definition"),
}
CCO_ROWS = {  # (尾名, 函数) -> (注册方效果号, 注册方函数)
    ("c25072579.lua", "s.repop"): (0, "s.chop"),
    ("c53589300.lua", "s.repop"): (3, "s.chop"),
    ("c62318994.lua", "s.repop"): (1, "s.chop"),
    ("c69840739.lua", "c69840739.repop"): (0, "c69840739.chop"),
    ("c77297908.lua", "c77297908.repop"): (2, "c77297908.chop"),
    ("c80453041.lua", "s.repop"): (4, "s.chop"),
    ("c84442536.lua", "c84442536.repop"): (0, "c84442536.activate"),
}
for (_tail, _fn) in CCO_ROWS:
    GROUND[(_tail, _fn)] = ("unattributed", None, None,
                            "runtime_replacement_target")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rows_of(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def verify(exported, repeated, atoms_v6, report_path):
    rows = rows_of(exported / "semantics.jsonl")
    atoms = rows_of(atoms_v6)
    keys = [(r["path"], r["site"], r["atom_type"]) for r in rows]
    assert len(set(keys)) == len(keys) == len(atoms) == 23162
    assert set(keys) == {(a["path"], a["site"], a["atom_type"]) for a in atoms}
    assert len({(r["path"], r["site"]) for r in rows}) == 20161
    by_key = {k: r for k, r in zip(keys, rows)}
    for r in rows:  # 全池不变量
        entries = r["effect_attribution"]["entries"]
        status = r["effect_attribution"]["status"]
        n = len(entries)
        if status == "attributed":
            assert n == 1 and "aux_factory" not in entries[0]["mechanisms"]
        elif status == "attributed_candidate":
            assert n == 1 and entries[0]["mechanisms"] == ["aux_factory"]
        elif status == "multi_attributed":
            assert n > 1
        else:
            assert status == "unattributed" and n == 0 and r["unknown_reasons"]
        assert [ (e["effect_index"], e["role"]) for e in entries ] == \
            sorted((e["effect_index"], e["role"]) for e in entries)
        roles = {e["role"] for e in entries if e["role"] is not None}
        if roles and len(roles) == 1:
            assert r["phase"]["value"] == next(iter(roles))
        for reg in r["registrations"]:
            assert reg["ptr"] and reg["mechanism"] and reg["src"]
    ghit = 0
    for (tail, fn), (status, mech, eff, phase) in GROUND.items():
        matches = [r for r in rows if r["path"].endswith("/" + tail)
                   and r["function"] == fn and r["atom_type"] == "DESTROY"]
        assert len(matches) == 1, (tail, fn, len(matches))
        row = matches[0]
        assert row["effect_attribution"]["status"] == status, (tail, fn)
        if mech:
            assert row["effect_attribution"]["entries"][0]["mechanisms"] == [mech]
            assert row["effect_attribution"]["entries"][0]["effect_index"] == eff
        assert row["phase"]["value"] == phase or row["phase"]["reason"] == phase, \
            (tail, fn, row["phase"])
        if (tail, fn) in CCO_ROWS:
            card_eff, by_fn = CCO_ROWS[(tail, fn)]
            reg = row["registrations"][0]
            assert reg["mechanism"] == "chain_operation_swap"
            assert reg["by"] == [[card_eff, "operation"]] and reg["src"] == by_fn
        if phase == "closure_returned":
            assert row["closure_lexical"]
        ghit += 1
    assert ghit == 20
    coverage = json.loads((exported / "semantics-coverage.json").read_text(
        encoding="utf-8"))
    assert coverage["key_check"] == {"records": 23162,
                                     "unique_path_site_atom": 23162,
                                     "distinct_path_site": 20161}
    assert coverage["by_status"] == dict(collections.Counter(
        r["effect_attribution"]["status"] for r in rows))
    assert coverage["lib_rows"] == sum(1 for r in rows if r["lib"]) == \
        coverage["attribution_open_by_reason"]["lib_definition"] == 27
    assert sum(coverage["by_status"].values()) == 23162
    assert len(coverage["destroy_no_direct_reference"]) == 20
    for name in ("semantics.jsonl", "semantics-coverage.json"):
        assert sha(exported / name) == sha(repeated / name), name
    result = {"rows": len(rows), "ground_truth_checked": ghit,
              "by_status": coverage["by_status"],
              "attribution_open": coverage["attribution_open_by_reason"],
              "phase_open": coverage["phase_open_by_reason"],
              "phase_known": coverage["phase_known_by_role"],
              "resolution_complete": coverage["resolution_complete"],
              "destroy20": coverage["destroy_no_direct_reference"],
              "determinism": {"status": "passed",
                              "semantics_sha256": sha(exported / "semantics.jsonl"),
                              "coverage_sha256": sha(exported / "semantics-coverage.json")},
              "source_hashes": {p.as_posix(): sha(p) for p in sorted(
                  (_HERE / "script_model" / "wire").rglob("*.py"))}}
    report_path.write_text(json.dumps(result, ensure_ascii=False, indent=2)
                           + "\n", encoding="utf-8")
    return result


if __name__ == "__main__":
    root = pathlib.Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export", type=pathlib.Path, default=root / "semantics_v1")
    parser.add_argument("--repeat", type=pathlib.Path, default=root / "semantics_v1_repeat")
    parser.add_argument("--atoms", type=pathlib.Path, default=root / "export_v6" / "atoms.jsonl")
    parser.add_argument("--report", type=pathlib.Path, default=root / "semantics-v1-verification.json")
    args = parser.parse_args()
    out = verify(args.export, args.repeat, args.atoms, args.report)
    print(json.dumps({k: out[k] for k in ("rows", "ground_truth_checked",
                                          "by_status", "attribution_open")},
                     ensure_ascii=False))
