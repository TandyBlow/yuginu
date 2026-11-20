"""Independent step-2 S1 verification: V2-backed evidence + frozen ground truth.
零生产导入。核验面：与 v6 atoms 逐记录联表（主键双侧 23,162、去重 site 20,161）；
V2 回查（效果号下界、证据/注册指针可解析且确实引用本行函数、闭包标记独立重判
——篡改即红）；S1a 冻结表 20 行地面真值；全池不变量；摘要交叉核对；双跑 sha。"""
import argparse
import collections
import hashlib
import json
import pathlib
import sqlite3

from verify_semantics_bindings import validate_row_facts
from verify_semantics_ground import CCO_ROWS, GROUND
from verify_semantics_proofs import (handlers_of, resolve, validate_entry,
                                     validate_lib_context)

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rows_of(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def references_function(node, function):
    tail = function.split(".")[-1]
    if not isinstance(node, dict):
        return False
    if node.get("node") == "Field":
        obj = node.get("obj") or {}
        dotted = obj.get("id", "") and obj.get("id") + "." + str(node.get("name"))
        return dotted == function
    if node.get("node") == "Name":
        return node.get("id") == function
    if node.get("node") == "Call":  # 工厂调用形态（c30339825）
        callee = node.get("callee") or {}
        obj = callee.get("obj") or {}
        return callee.get("node") == "Field" and \
            obj.get("id", "?") + "." + str(callee.get("name")) == function
    return any(references_function(v, function) for v in node.values()
               if isinstance(v, (dict, list)))


def closure_flag(script, site):
    segs = (site or "").split("/")
    for end in range(len(segs) - 1, 1, -1):
        try:
            node = resolve(script, "/".join(segs[:end]))
        except (KeyError, IndexError, ValueError, TypeError):
            continue
        if isinstance(node, dict) and node.get("node") in ("FuncLit",
                                                           "LocalFuncDef"):
            return True
    return False


def check_against_v2(rows, db_path):
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    blobs, handler_cache, card_cache = {}, {}, {}

    def _load_card(p):
        if p not in card_cache:
            hit = conn.execute("SELECT json FROM v2_script WHERE path=?",
                               (p,)).fetchone()
            card_cache[p] = json.loads(hit[0]) if hit else None
        return card_cache[p]

    for row in rows:
        path = row["path"]
        if path not in blobs:
            blob = conn.execute("SELECT json FROM v2_script WHERE path=?",
                                (path,)).fetchone()
            assert blob is not None, f"V2 缺行 {path}"
            blobs[path] = json.loads(blob[0])
            handler_cache[path] = handlers_of(blobs[path])
        script = blobs[path]
        n_effects = len(script.get("effects") or [])
        fn = row["function"] or ""
        validate_row_facts(script, row, handler_cache[path])
        for entry in row["effect_attribution"]["entries"]:
            assert isinstance(entry["effect_index"], int) \
                and 0 <= entry["effect_index"] < n_effects, \
                f"效果号越界 {path} {entry['effect_index']}"
            validate_entry(script, fn, entry, handler_cache[path])
        assert row["closure_lexical"] == closure_flag(script, row["site"]), \
            f"闭包标记不符 {path} {row['site']}"
        for reg in row["registrations"]:
            if reg["mechanism"] == "lib_pass_through":
                validate_lib_context(script, reg, fn, _load_card)
                continue
            assert references_function(resolve(script, reg["ptr"]), fn), path
            if reg["anchor"] is not None:
                assert 0 <= reg["anchor"] < n_effects, f"锚越界 {path}"
    conn.close()
    return len(blobs)


def verify(exported, repeated, atoms_v6, report_path, db_path=None):
    if db_path is None:
        db_path = pathlib.Path(__file__).resolve().parents[3] / \
            "script_model" / "_out" / "v2.sqlite3"
    rows = rows_of(exported / "semantics.jsonl")
    atoms = rows_of(atoms_v6)
    keys = [(r["path"], r["site"], r["atom_type"]) for r in rows]
    assert len(set(keys)) == len(keys) == len(atoms) == 23162
    assert set(keys) == {(a["path"], a["site"], a["atom_type"]) for a in atoms}
    assert len({(r["path"], r["site"]) for r in rows}) == 20161
    for r in rows:  # 全池不变量
        entries = r["effect_attribution"]["entries"]
        status = r["effect_attribution"]["status"]
        if status == "attributed":
            assert len(entries) == 1 \
                and "aux_factory" not in entries[0]["mechanisms"]
        elif status == "attributed_candidate":
            assert len(entries) == 1 \
                and entries[0]["mechanisms"] == ["aux_factory"]
        elif status == "multi_attributed":
            assert len(entries) > 1
        else:
            assert status == "unattributed" and not entries \
                and r["unknown_reasons"]
        assert [(e["effect_index"], e["role"]) for e in entries] == \
            sorted(((e["effect_index"], e["role"]) for e in entries),
                   key=lambda er: (er[0], er[1] is None, er[1] or ""))
        roles = {e["role"] for e in entries if e["role"] is not None}
        if roles and len(roles) == 1 \
                and all(e["role"] is not None for e in entries):
            assert r["phase"]["value"] == next(iter(roles))
        if r["chain_truncated"]:
            assert not r["effect_attribution"]["resolution_complete"]
    scripts_checked = check_against_v2(rows, db_path)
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
        ghit += 1
    assert ghit == 20
    coverage = json.loads((exported / "semantics-coverage.json").read_text(
        encoding="utf-8"))
    assert coverage["key_check"] == {"records": 23162,
                                     "unique_path_site_atom": 23162,
                                     "distinct_path_site": 20161}
    assert coverage["by_status"] == dict(collections.Counter(
        r["effect_attribution"]["status"] for r in rows))
    assert sum(coverage["by_status"].values()) == 23162
    assert len(coverage["destroy_no_direct_reference"]) == 20
    for name in ("semantics.jsonl", "semantics-coverage.json"):
        assert sha(exported / name) == sha(repeated / name), name
    result = {"rows": len(rows), "scripts_checked": scripts_checked,
              "ground_truth_checked": ghit, "by_status": coverage["by_status"],
              "attribution_open": coverage["attribution_open_by_reason"],
              "phase_open": coverage["phase_open_by_reason"],
              "phase_known": coverage["phase_known_by_role"],
              "destroy20": coverage["destroy_no_direct_reference"],
              "determinism": {"status": "passed",
                              "semantics_sha256": sha(exported / "semantics.jsonl"),
                              "coverage_sha256": sha(exported / "semantics-coverage.json")},
              }
    report_path.write_text(json.dumps(result, ensure_ascii=False, indent=2)
                           + "\n", encoding="utf-8")
    return result


if __name__ == "__main__":
    root = pathlib.Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export", type=pathlib.Path, default=root / "semantics_v1")
    parser.add_argument("--repeat", type=pathlib.Path, default=root / "semantics_v1_repeat")
    parser.add_argument("--atoms", type=pathlib.Path, default=root / "export_v6" / "atoms.jsonl")
    parser.add_argument("--db", type=pathlib.Path, default=pathlib.Path(
        "script_model/_out/v2.sqlite3"))
    parser.add_argument("--report", type=pathlib.Path, default=root / "semantics-v1-verification.json")
    args = parser.parse_args()
    out = verify(args.export, args.repeat, args.atoms, args.report, args.db)
    print(json.dumps({k: out[k] for k in ("rows", "scripts_checked",
                                          "ground_truth_checked",
                                          "by_status")}, ensure_ascii=False))
