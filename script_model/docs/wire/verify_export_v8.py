# -*- coding: utf-8 -*-
"""独立 v8 导出核验（主面）。零生产导入。

核验面：双跑四件逐字节；v8 atoms 每行以「v7 同序原始行去行尾换行与最末
右括号，接 `, "actions":`」为精确字节前缀，最后两键固定 actions/reasons
（JSON 剔两键投影只作辅助；空白、转义或数值拼写改变即使解析值相等也拒收）；
内嵌两键与冻结 actions/reasons 行按完整键联表并核对 function 后逐字段精确
相等，记录序服从 v7，SEARCH/SEND_TO_HAND 同 site 双记录均保留；gaps/
guards 与 v7 逐字节；coverage 旧键逐键=v7、semantics_summary 不变、仅新增
parameters_summary；run 稳定字段集另核且与 v7 同参数（evidence/hash）。
verify() 另做池级锚：内嵌 38 件清单漂移闸（--frozen-manifest 可覆盖清单）、
三源 SHA 对账、atoms 全件 SHA=内嵌投影锚、池级行数事实。
"""
import argparse
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from verify_export_v8_anchors import (PROJECTION_SHA256, SOURCE_SHA256,
                                      check_manifest, load_manifest, sha)

NEW_KEYS = ("actions", "reasons")
DETERMINISTIC = ("atoms.jsonl", "gaps.jsonl", "guards.jsonl",
                 "coverage.json")


def lines(path):
    return pathlib.Path(path).read_text(encoding="utf-8").splitlines()


def key_of(row):
    return (row["path"], row["site"], row["atom_type"])


def index_rows(path, label):
    rows = [json.loads(line) for line in lines(path)]
    by_key = {key_of(r): r for r in rows}
    assert len(by_key) == len(rows), f"duplicate {label} identity"
    return len(rows), by_key


def check_atoms(art, v7_dir, acts_path, reas_path):
    """字节前缀/尾键序/投影辅助/旁路联表精确投影/记录序与双记录保留。"""
    v7_lines = lines(pathlib.Path(v7_dir) / "atoms.jsonl")
    v8_lines = lines(art / "atoms.jsonl")
    assert len(v8_lines) == len(v7_lines), "row count vs v7"
    act_total, act_idx = index_rows(acts_path, "actions")
    rea_total, rea_idx = index_rows(reas_path, "reasons")
    atoms, prev = [], None
    for v7l, v8l in zip(v7_lines, v8_lines):
        assert v8l.startswith(v7l[:-1] + ', "actions":'), \
            f"byte prefix {v7l[:60]}"
        row = json.loads(v8l)
        assert list(row)[-2:] == list(NEW_KEYS), "tail key order"
        proj = {k: row[k] for k in row if k not in NEW_KEYS}
        assert proj == json.loads(v7l), f"projection mismatch {prev}"
        key = key_of(row)
        act, rea = act_idx.get(key), rea_idx.get(key)
        assert act is not None and rea is not None, f"bypass row missing {key}"
        assert act["function"] == rea["function"] == row["function"], key
        assert row["actions"] == {f: act[f] for f in
                                  ("applicable", "dimensions")}, key
        assert row["reasons"] == {f: rea[f] for f in
                                  ("applicable", "reason", "syntax")}, key
        atoms.append(row)
        prev = key
    assert (act_total, rea_total) == (len(atoms), len(atoms)), "bypass totals"
    return atoms


def check_frozen_compat(art, v7_dir):
    for name in ("gaps.jsonl", "guards.jsonl"):
        assert (art / name).read_bytes() == \
            (pathlib.Path(v7_dir) / name).read_bytes(), f"{name} vs v7"
    cov8 = json.loads((art / "coverage.json").read_text(encoding="utf-8"))
    cov7 = json.loads((pathlib.Path(v7_dir) / "coverage.json")
                      .read_text(encoding="utf-8"))
    assert set(cov8) == set(cov7) | {"parameters_summary"}, "coverage keys"
    for key, value in cov7.items():
        assert cov8[key] == value, f"coverage old key {key}"
    return cov8


def check_run(art, repeat, v7_dir):
    runs = [json.loads((pathlib.Path(folder) / "run.json")
                       .read_text(encoding="utf-8"))
            for folder in (art, repeat, v7_dir)]
    stable = ("rows", "atoms", "gaps", "exit_code", "sem", "guards",
              "expect_build_zip_hash", "evidence", "cards")
    assert {k: runs[0][k] for k in stable} == \
        {k: runs[1][k] for k in stable}, "run stable fields vs repeat"
    assert {k: runs[0][k] for k in stable[4:]} == \
        {k: runs[2][k] for k in stable[4:]}, "run parameters vs v7"
    assert (runs[0]["schema"], runs[0]["parameters"]) == ("v8", True), \
        "run schema/parameters"
    return runs[0]


def verify_core(art, repeat, v7, acts_path, reas_path):
    """结构面（夹具可复用）：双跑/前缀/联表/冻结兼容/run 契约。"""
    art, repeat, v7 = pathlib.Path(art), pathlib.Path(repeat), \
        pathlib.Path(v7)
    for name in DETERMINISTIC:
        assert (art / name).read_bytes() == \
            (repeat / name).read_bytes(), f"double-run mismatch {name}"
    atoms = check_atoms(art, v7, acts_path, reas_path)
    cov = check_frozen_compat(art, v7)
    run = check_run(art, repeat, v7)
    assert run["exit_code"] == 0, "zero-error acceptance exit code"
    assert all(r["status"] != "error" for r in cov["per_card"]), \
        "per_card zero error"
    return {"rows": len(atoms), "guards": run["guards"],
            "run_exit": run["exit_code"],
            "atoms_sha256": sha(art / "atoms.jsonl"),
            "applicable": sum(1 for r in atoms
                              if r["actions"]["applicable"]),
            "reason_applicable": sum(1 for r in atoms
                                     if r["reasons"]["applicable"])}


def verify(art, repeat, v7, acts_path, reas_path, report,
           manifest_override=None):
    root = pathlib.Path(__file__).resolve().parents[3]
    result = verify_core(art, repeat, v7, acts_path, reas_path)
    manifest_count = check_manifest(load_manifest(manifest_override), root)
    assert manifest_count >= 38, "frozen manifest size"
    result["manifest_checked"] = manifest_count
    assert result["atoms_sha256"] == PROJECTION_SHA256, \
        "atoms projection anchor"
    assert sha(pathlib.Path(v7) / "atoms.jsonl") \
        == SOURCE_SHA256["v7_atoms"], "v7 source drift"
    assert sha(acts_path) == SOURCE_SHA256["actions"], "actions source drift"
    assert sha(reas_path) == SOURCE_SHA256["reasons"], "reasons source drift"
    assert (result["rows"], result["guards"]) == (23162, 38887), "pool rows"
    assert result["run_exit"] == 0, "pool exit code"
    assert (result["applicable"], result["reason_applicable"]) == \
        (8629, 16472), "pool applicability"
    pathlib.Path(report).write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8")
    return result


if __name__ == "__main__":
    here = pathlib.Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--art", type=pathlib.Path, default=here / "export_v8")
    parser.add_argument("--repeat", type=pathlib.Path,
                        default=here / "export_v8_repeat")
    parser.add_argument("--v7", type=pathlib.Path, default=here / "export_v7")
    parser.add_argument("--actions", type=pathlib.Path,
                        default=here / "semantics-actions"
                               / "semantics-actions.jsonl")
    parser.add_argument("--reasons", type=pathlib.Path,
                        default=here / "semantics-reasons"
                               / "semantics-reasons.jsonl")
    parser.add_argument("--report", type=pathlib.Path,
                        default=here / "export-v8-verification.json")
    parser.add_argument("--frozen-manifest", default=None,
                        help="本地 38 件清单 JSON，覆盖内嵌默认锚")
    args = parser.parse_args()
    out = verify(args.art, args.repeat, args.v7, args.actions, args.reasons,
                 args.report, args.frozen_manifest)
    print(json.dumps({k: out[k] for k in ("rows", "guards",
                                          "manifest_checked")},
                     ensure_ascii=False))
