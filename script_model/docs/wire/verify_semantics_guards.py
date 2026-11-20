"""Independent S3 guard verification. 零生产导入。

核验面：产物与双跑逐字节一致；请求指针集合（site/witness/derivation/
protocol_region 四族）从冻结 S2 jsonl + v6 coverage 独立重建，逐键与
families 全等（拒绝漏行/多行/来源族篡改）；全部请求 path 须在源库存在、
实际回查 (path,ptr) 键集＝完整请求键集（源库缺卡即红，不得静默跳过）；
全部指针 RFC 6901 回查；守卫链按固定规范镜像重算（verify_guards_mirror）
逐行全等；v6 全部 summon group 的 region 直接查产物 protocol_region 行，
region 级与组级 conditional/looped OR 全等（475/79）；lit 观测闸门
（taken 零 lit=false、negated 零 lit=true——仅限本冻结输入版本，镜像与
产物双向计零）；coverage 计数、sha256 与 DB build hash 交叉。
池级计数断言（23,162/38,887/四族数）只在 verify()；replay() 为可单测
核心，接受任意一致的小环境。
"""
import argparse
import collections
import hashlib
import json
import pathlib
import sqlite3

from verify_guards_mirror import chain, region_flags, resolve


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def request_set(targets_rows, coverage_v6):
    """独立重建请求指针集：{path: {ptr: families 固定序}}。"""
    order = ("site", "witness", "derivation", "protocol_region")
    fams = collections.defaultdict(lambda: collections.defaultdict(set))
    for row in targets_rows:
        fams[row["path"]][row["site"]].add("site")
        for w in row.get("witnesses") or ():
            fams[row["path"]][w].add("witness")
        for d in row.get("derivations") or ():
            for p in d.get("ptrs") or ():
                fams[row["path"]][p].add("derivation")
    for g in coverage_v6["special_summon_protocol"]["groups"]:
        for r in g["regions"]:
            fams[g["path"]][r["site"]].add("protocol_region")
    return {p: {ptr: [f for f in order if f in fs]
                for ptr, fs in ptrs.items()}
            for p, ptrs in fams.items()}


def replay(rows, targets_rows, coverage_v6, db):
    """逐卡镜像回查核心：断言请求 path 在源库、实际回查键集=完整请求集、
    产物键集=请求集、逐行 families/RFC6901/镜像全等、region 与组级
    flags 全等。返回 (full_keys, lit_bad, groups, per_group)。"""
    want = request_set(targets_rows, coverage_v6)
    row_by_key = {(r["path"], r["ptr"]): r for r in rows}
    assert len(row_by_key) == len(rows), "主键重复"
    full = {(p, ptr) for p, ptrs in want.items() for ptr in ptrs}
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        db_paths = {p for (p,) in
                    conn.execute("SELECT path FROM v2_script")}
        absent = sorted(p for p in want if p not in db_paths)
        assert not absent, f"源库缺卡 {absent[:5]}"
        by_path = collections.defaultdict(list)
        for g in coverage_v6["special_summon_protocol"]["groups"]:
            by_path[g["path"]].append(g)
        per_group, checked = {}, set()
        lit_bad = {"taken_lit_false": 0, "negated_lit_true": 0}
        for path, blob in conn.execute(
                "SELECT path, json FROM v2_script ORDER BY path"):
            if path not in want:
                continue
            script = json.loads(blob)
            for ptr, families in want[path].items():
                checked.add((path, ptr))
                row = row_by_key.get((path, ptr))
                assert row is not None, f"漏行 {path} {ptr}"
                assert row["families"] == families, \
                    f"families 篡改 {path} {ptr}"
                resolve(script, ptr)  # RFC 6901 全量回查
                mirror = chain(script, ptr)
                assert row["guards"] == mirror, \
                    f"守卫链与镜像不符 {path} {ptr}"
                for el in mirror:
                    if el["kind"] != "if":
                        continue
                    lit_bad["taken_lit_false"] += any(
                        e["lit"] == "false" for e in el["taken"])
                    lit_bad["negated_lit_true"] += any(
                        e["lit"] == "true" for e in el["negated"])
            for g in by_path.get(path, ()):
                acc = []
                for r in g["regions"]:
                    row = row_by_key.get((path, r["site"]))
                    assert row is not None \
                        and "protocol_region" in row["families"], \
                        f"region 行缺失 {path} {r['site']}"
                    flags = region_flags(row["guards"], script, r["site"])
                    assert flags == r["flags"], \
                        f"region flags 不符 {path} {r['site']}"
                    acc.append(flags)
                per_group[g["id"]] = acc
    finally:
        conn.close()  # 断言路径也必须释放（Windows 文件锁）
    assert checked == full, f"未回查 {sorted(full - checked)[:5]}"
    assert set(row_by_key) == full, "多行"
    return full, lit_bad, coverage_v6["special_summon_protocol"]["groups"], \
        per_group


def verify(art, repeat, targets, v6, db, report):
    art, rep = pathlib.Path(art), pathlib.Path(repeat)
    raw = (art / "semantics-guards.jsonl").read_bytes()
    assert raw == (rep / "semantics-guards.jsonl").read_bytes(), "双跑不一致"
    cov_bytes = (art / "semantics-guards-coverage.json").read_bytes()
    assert cov_bytes == (rep / "semantics-guards-coverage.json").read_bytes()
    rows = [json.loads(line) for line in raw.decode("utf-8").splitlines()]
    coverage = json.loads(cov_bytes.decode("utf-8"))
    targets_rows = [json.loads(line) for line in pathlib.Path(targets)
                    .read_text(encoding="utf-8").splitlines()]
    coverage_v6 = json.loads(
        pathlib.Path(v6).read_text(encoding="utf-8"))
    assert coverage["sources"]["sha256_targets"] == sha(pathlib.Path(targets))
    assert coverage["sources"]["sha256_v6"] == sha(pathlib.Path(v6))
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    meta = dict(conn.execute("SELECT key, value FROM meta"))
    conn.close()
    assert meta.get("build_complete") == "1", "build_incomplete"
    assert coverage["sources"]["build_zip_hash"] == \
        meta.get("build_zip_hash"), "build hash 交叉不符"

    full, lit_bad, groups, per_group = replay(rows, targets_rows,
                                              coverage_v6, db)
    assert lit_bad == {"taken_lit_false": 0, "negated_lit_true": 0}, lit_bad
    cond_n = sum(any(f["conditional"] for f in fs)
                 for fs in per_group.values())
    loop_n = sum(any(f["looped"] for f in fs) for fs in per_group.values())
    assert len(per_group) == len(groups), "组缺失"
    assert cond_n == 475 and loop_n == 79, (cond_n, loop_n)
    for g in groups:
        acc = per_group[g["id"]]
        assert any(f["conditional"] for f in acc) == g["conditional"] \
            and any(f["looped"] for f in acc) == g["looped"], \
            f"组级 OR 不符 {g['id']}"

    assert len(targets_rows) == 23162
    fam = collections.Counter(f for r in rows for f in r["families"])
    assert fam == {"site": 20161, "witness": 15002, "derivation": 3149,
                   "protocol_region": 575}, fam
    assert len(rows) == len(full) == 38887, (len(rows), len(full))
    kinds = collections.Counter(el["kind"] for r in rows
                                for el in r["guards"])
    assert coverage["rows"] == len(rows) and coverage["errors"] == []
    assert coverage["key_check"] == {"records": 23162,
                                     "distinct_site_family_rows": 20161,
                                     "unique_path_ptr": 38887}
    assert coverage["families"] == dict(sorted(fam.items()))
    assert coverage["guard_kinds"] == dict(sorted(kinds.items()))
    assert coverage["closure_crossings"] == kinds.get("closure", 0)
    assert coverage["lit_observation"] == {"taken_lit_false": 0,
                                           "negated_lit_true": 0}
    result = {"rows": len(rows), "families": dict(sorted(fam.items())),
              "guard_kinds": dict(sorted(kinds.items())),
              "groups_checked": len(groups),
              "regions_checked": sum(len(g["regions"]) for g in groups),
              "conditional_groups": cond_n, "looped_groups": loop_n,
              "lit_observation": "passed", "determinism": "passed"}
    pathlib.Path(report).write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8")
    return result


if __name__ == "__main__":
    root = pathlib.Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--guards", type=pathlib.Path,
                        default=root / "semantics-guards")
    parser.add_argument("--repeat", type=pathlib.Path,
                        default=root / "semantics-guards_repeat")
    parser.add_argument("--targets", type=pathlib.Path,
                        default=root / "semantics-targets"
                        / "semantics-targets.jsonl")
    parser.add_argument("--v6", type=pathlib.Path,
                        default=root / "export_v6" / "coverage.json")
    parser.add_argument("--db", type=pathlib.Path,
                        default=pathlib.Path("script_model/_out/v2.sqlite3"))
    parser.add_argument("--report", type=pathlib.Path,
                        default=root / "semantics-guards-verification.json")
    args = parser.parse_args()
    out = verify(args.guards, args.repeat, args.targets, args.v6, args.db,
                 args.report)
    print(json.dumps({k: out[k] for k in ("rows", "families",
                                          "conditional_groups",
                                          "looped_groups")},
                     ensure_ascii=False))
