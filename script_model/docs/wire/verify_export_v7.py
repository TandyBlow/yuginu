"""Independent S4 export_v7 verification. 零生产导入。

核验面：双跑四件逐字节一致（run.json 稳定字段集另核）；v7 atoms 每行以
「v6 同序行去行尾换行与最末右括号，接 `, "semantics":`」为精确字节前缀
（旧字段原始字节冻结；JSON 剔三键投影比对只作辅助）；三个新键固定尾序；
semantics/targets 内嵌与冻结 S1/S2 行按完整 (path,site,atom_type) 三元键
联表并核对 function（无缺失/重复/额外语义行）；guards 内嵌与冻结 S3
(path,site) 行相等，guards.jsonl 与冻结 S3 逐字节一致（四族档案范围，
不宣称覆盖全部内嵌证据指针）；gaps.jsonl 与 v6 逐字节；coverage 旧键逐
键=v6、新键仅 semantics_summary；semantics_summary 从产物独立重算并核对
分账闭合（不复制冻结数字，不 import 生产装配器）。
"""
import argparse
import collections
import json
import pathlib

DROP1 = ("path", "site", "atom_type", "function", "registrations")
DROP2 = ("path", "site", "atom_type", "function")
NEW_KEYS = ("semantics", "targets", "guards")


def _lines(path):
    return pathlib.Path(path).read_text(encoding="utf-8").splitlines()


def _plain(v):
    if isinstance(v, collections.Counter):
        return dict(sorted(v.items()))
    if isinstance(v, dict):
        return {k: _plain(x) for k, x in v.items()}
    return v


def _retally(atoms, guard_rows):
    """从产物独立重算摘要（镜像固定口径，不 import 生产）。"""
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
            s2["legacy_search"]["confirmed" if link == "confirmed"
                else "unresolved"] += 1
    s3 = {"rows": len(guard_rows), "families": c(), "guard_kinds": c(),
          "closure_crossings": 0}
    for g in guard_rows:
        s3["families"].update(g["families"])
        for el in g["guards"]:
            s3["guard_kinds"][el["kind"]] += 1
            s3["closure_crossings"] += el["kind"] == "closure"
    return {"s1": _plain(s1), "s2": _plain(s2), "s3": _plain(s3)}


def verify(art, repeat, v6, s1p, s2p, s3p, report):
    art, v6 = pathlib.Path(art), pathlib.Path(v6)
    for name in ("atoms.jsonl", "gaps.jsonl", "coverage.json",
                 "guards.jsonl"):
        assert (art / name).read_bytes() == \
            (pathlib.Path(repeat) / name).read_bytes(), f"双跑不一致 {name}"
    v6_lines = _lines(v6 / "atoms.jsonl")
    v7_lines = _lines(art / "atoms.jsonl")
    assert len(v7_lines) == len(v6_lines) == 23162
    atoms, s1_idx, s2_idx, s3_idx = [], {}, {}, {}
    s1_rows = [json.loads(l) for l in _lines(s1p)]
    s2_rows = [json.loads(l) for l in _lines(s2p)]
    assert len(s1_rows) == 23162 and len(s2_rows) == 23162, "S1/S2 行数"
    for r in s1_rows:
        key = (r["path"], r["site"], r["atom_type"])
        assert key not in s1_idx, f"S1 重复身份行 {key}"
        s1_idx[key] = r
    for r in s2_rows:
        key = (r["path"], r["site"], r["atom_type"])
        assert key not in s2_idx, f"S2 重复键 {key}"
        s2_idx[key] = r
    for line in _lines(s3p):
        r = json.loads(line)
        if "site" in r["families"]:
            s3_idx[(r["path"], r["ptr"])] = r["guards"]
    seen1, seen2 = set(), set()
    for v6l, v7l in zip(v6_lines, v7_lines):
        prefix = v6l[:-1] + ', "semantics":'
        assert v7l.startswith(prefix), f"字节前缀不符 {v6l[:80]}..."
        row = json.loads(v7l)
        assert list(row)[-3:] == list(NEW_KEYS), "新键尾序不符"
        proj = {k: v for k, v in row.items() if k not in NEW_KEYS}
        assert proj == json.loads(v6l), "剔键投影与 v6 不符（辅助）"
        key = (row["path"], row["site"], row["atom_type"])
        r1, r2 = s1_idx.get(key), s2_idx.get(key)
        assert r1 is not None and r2 is not None, f"语义行缺失 {key}"
        assert r1["function"] == r2["function"] == row["function"], key
        assert row["semantics"] == {k: v for k, v in r1.items()
                                    if k not in DROP1}, f"semantics 不符 {key}"
        assert row["targets"] == {k: v for k, v in r2.items()
                                  if k not in DROP2}, f"targets 不符 {key}"
        assert row["guards"] == s3_idx.get((row["path"], row["site"])), \
            f"guards 不符 {key}"
        seen1.add(key)
        seen2.add(key)
        atoms.append(row)
    assert seen1 == set(s1_idx) and seen2 == set(s2_idx), "额外语义行"
    want_sites = {(r["path"], r["site"]) for r in atoms}
    assert set(s3_idx) == want_sites, "site 族档案与行位点集不等"
    guard_rows = [json.loads(l) for l in _lines(art / "guards.jsonl")]
    assert (art / "guards.jsonl").read_bytes() == \
        pathlib.Path(s3p).read_bytes(), "guards 档案与冻结 S3 不一致"
    assert len(guard_rows) == 38887
    assert (art / "gaps.jsonl").read_bytes() == \
        (v6 / "gaps.jsonl").read_bytes(), "gaps 与 v6 不一致"
    cov7 = json.loads((art / "coverage.json")
                      .read_text(encoding="utf-8"))
    cov6 = json.loads((v6 / "coverage.json").read_text(encoding="utf-8"))
    assert set(cov7) == set(cov6) | {"semantics_summary"}, "coverage 键集"
    for k, v in cov6.items():
        assert cov7[k] == v, f"coverage 旧键变化 {k}"
    want = _retally(atoms, guard_rows)
    got = cov7["semantics_summary"]
    assert set(got) == {"schema_version", "rows", "semantic_error_cards",
                        "scope_notes", "s1", "s2", "s3"}, "摘要键集"
    assert got["schema_version"] == 1, "摘要 schema_version"
    assert isinstance(got["scope_notes"], dict) and set(got["scope_notes"]) \
        == {"semantics", "targets", "guards", "legacy"}, "scope_notes 键集"
    assert got["rows"] == 23162 and got["semantic_error_cards"] == 0
    assert got["s1"] == want["s1"] and got["s2"] == want["s2"] \
        and got["s3"] == want["s3"], "摘要重算不符"
    assert sum(want["s1"]["by_status"].values()) == 23162, "s1 分账闭合"
    assert want["s2"]["applicable"] + want["s2"]["not_applicable"] == 23162
    leg = want["s2"]["legacy_search"]
    assert leg["confirmed"] + leg["unresolved"] == leg["rows"], "legacy 闭合"
    run = json.loads((art / "run.json").read_text(encoding="utf-8"))
    run2 = json.loads((pathlib.Path(repeat) / "run.json")
                      .read_text(encoding="utf-8"))
    stable = ("rows", "atoms", "gaps", "exit_code", "schema", "sem",
              "guards", "expect_build_zip_hash", "evidence", "cards")
    assert {k: run[k] for k in stable} == {k: run2[k] for k in stable}
    assert (run["schema"], run["sem"], run["guards"]) == ("v7", True, 38887)
    run6 = json.loads((v6 / "run.json").read_text(encoding="utf-8"))
    assert run["rows"] == 13224 and run["atoms"] == 23162 \
        and run["gaps"] == run6["gaps"], "run 行数事实"
    assert run["exit_code"] == 0, "零错误全池验收的退出码"
    assert run["evidence"] == run6["evidence"] \
        and run["expect_build_zip_hash"] == run6["expect_build_zip_hash"], \
        "v6 同参数验收"
    assert all(r["status"] != "error" for r in cov7["per_card"]), \
        "per_card 零错误"
    result = {"rows": len(atoms), "guards_rows": len(guard_rows),
              "s1_by_status": want["s1"]["by_status"],
              "s2_by_origin": want["s2"]["by_origin"],
              "s3_families": want["s3"]["families"],
              "byte_prefix": "passed", "determinism": "passed"}
    pathlib.Path(report).write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8")
    return result


if __name__ == "__main__":
    root = pathlib.Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--art", type=pathlib.Path,
                        default=root / "export_v7")
    parser.add_argument("--repeat", type=pathlib.Path,
                        default=root / "export_v7_repeat")
    parser.add_argument("--v6", type=pathlib.Path, default=root / "export_v6")
    parser.add_argument("--s1", type=pathlib.Path,
                        default=root / "semantics_v2" / "semantics.jsonl")
    parser.add_argument("--s2", type=pathlib.Path,
                        default=root / "semantics-targets"
                        / "semantics-targets.jsonl")
    parser.add_argument("--s3", type=pathlib.Path,
                        default=root / "semantics-guards"
                        / "semantics-guards.jsonl")
    parser.add_argument("--report", type=pathlib.Path,
                        default=root / "export-v7-verification.json")
    args = parser.parse_args()
    out = verify(args.art, args.repeat, args.v6, args.s1, args.s2, args.s3,
                 args.report)
    print(json.dumps({k: out[k] for k in ("rows", "guards_rows")},
                     ensure_ascii=False))
