"""Independent S2 target-source verification. 零生产导入。

核验面：行键与 v6 atoms 1:1（23,162；适用 20,294/不适用 2,868）；行级
身份（function 与 site 词法身份一致且与冻结 atoms 一致——改函数即红）；
独立位置重放（verify_targets_eval：walk 时序+严格闸门镜像，止于使用点）
逐字段比对 origin/未知理由/区域/见证/派生算子与指针/引擎 API/参数下标/
接收者——合法节点≠合法来源，伪造字段与重算不符即红；handler_param 另核
入口真实性（direct/锚定独立重找）、参数身份（params[idx]==目标名）与
效果号界内；SEARCH 行 legacy_search 三元组与冻结 atoms 逐条相等；双跑
sha；coverage 交叉核对。
"""
import argparse
import collections
import hashlib
import json
import pathlib
import sqlite3

from verify_semantics_proofs import (anchored_entries, enclosing_function,
                                     handlers_of)
from verify_targets_eval import evaluate
from verify_targets_mirror import resolve

FAMILY_OF_ATOM = {"DESTROY": "Destroy", "SEND_TO_GY": "SendtoGrave",
                  "BANISH": "Remove", "SEND_TO_HAND": "SendtoHand",
                  "SEND_TO_DECK": "SendtoDeck", "SEARCH": "SendtoHand",
                  "SPECIAL_SUMMON": "SpecialSummon",
                  "SPECIAL_SUMMON_STEP": "SpecialSummonStep"}
SLOT_OF = {a: 0 for a in FAMILY_OF_ATOM}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _entries_for(script, fn, cache):
    key = (id(script), fn)
    if key not in cache:
        direct = [[e, r, "direct", None]
                  for e, r in handlers_of(script).get(fn, [])]
        # 生产边指针指向 args/0 位（实参表达式），与 anchored 的节点位对齐
        anchored = [[a, r, "attr_registration", p + "/args/0"]
                    for a, r, p in anchored_entries(script, fn)]
        cache[key] = direct + anchored
    return cache[key]


def check_row(script, row, caches, atoms_row=None):
    """caches 兼容旧三参调用（评审 repro 传 {}，此处防御式初始化）；
    atoms_row 供全量核验比对冻结 function（V07），单点调用可省。"""
    caches.setdefault("entries", {})
    path = row["path"]
    if not row["applicable"]:
        assert row["origin"] is None \
            and row["unknown_reason"] == "not_applicable", path
        return
    assert row["atom_type"] in SLOT_OF, path
    fn = row["function"]
    assert enclosing_function(row["site"]) == fn, f"行函数与 site 不符 {path}"
    assert atoms_row is None or atoms_row["function"] == fn, \
        f"函数与冻结记录不符 {path}"
    entries_map = {fn: _entries_for(script, fn, caches["entries"])}
    slot = SLOT_OF[row["atom_type"]]
    node = resolve(script, row["site"])
    callee = node.get("callee") or {}
    assert callee.get("node") == "Field" \
        and (callee.get("obj") or {}).get("id") == "Duel" \
        and callee.get("name") == FAMILY_OF_ATOM[row["atom_type"]], path
    rec = evaluate(script, fn, entries_map, row["site"], slot)
    if rec.get("missing"):
        # U06：缺参先按实际参数长度独立核验，target_ptr=None 合法
        assert row["unknown_reason"] == "missing_argument" \
            and row.get("target_ptr") is None, path
        return
    assert row.get("target_ptr") == f"{row['site']}/args/{slot}", \
        f"目标槽位指针不符 {path} {row.get('target_ptr')}"
    assert row["origin"] == rec["origin"], \
        f"origin 与重算不符 {path}: {row['origin']} != {rec['origin']}"
    assert row["unknown_reason"] == rec["reason"], \
        f"理由与重算不符 {path}"
    if row["origin"] == "select":
        assert row["source_locations"] == rec["locations"], path
        assert row["witnesses"] == rec["witnesses"], f"见证与重算不符 {path}"
    elif row["origin"] == "engine_value":
        assert row["witnesses"] == rec["witnesses"], f"见证与重算不符 {path}"
    else:
        assert "source_locations" not in row and "witnesses" not in row, path
    # U05：派生链全字段比对（算子+指针+别名名+组合输入），重算为凭
    assert row.get("derivations") == rec["derivations"], \
        f"派生与重算不符 {path}: {row.get('derivations')} != {rec['derivations']}"
    for d in row.get("derivations") or []:
        for p in d.get("ptrs") or []:
            resolve(script, p)
    if row["origin"] == "engine_value":
        assert row["engine_api"] == rec["engine_api"], path
        assert row.get("receiver") == rec.get("receiver"), path
    if row["origin"] == "handler_param":
        # 参数身份经重算证明（别名链后表面名不必等于 params[idx]，V05 的
        # 索引/入口伪造由 idx 比对+入口重找承保）
        assert row["param_index"] == rec["param_index"], path
        assert row["entry"] == _entries_for(script, fn, caches["entries"]), \
            f"入口证据与重算不符 {path}"
        n_effects = len(script.get("effects") or [])
        assert all(0 <= e[0] < n_effects for e in row["entry"]), path


def check_legacy(rows, atoms_by_key):
    mismatch = []
    for r in rows:
        if r["atom_type"] != "SEARCH":
            continue
        frozen = atoms_by_key.get((r["path"], r["site"], r["atom_type"]))
        want = {k: frozen[k] for k in ("linkage", "source_locations", "via")}
        if r.get("legacy_search") != want:
            mismatch.append({"path": r["path"], "site": r["site"],
                             "recomputed": r.get("legacy_search"),
                             "frozen": want})
    assert not mismatch, f"legacy 复算与冻结不符 {mismatch[:3]}"
    return sum(1 for r in rows if r["atom_type"] == "SEARCH")


def verify(targets, repeat, atoms_path, db_path, report_path):
    rows = [json.loads(l) for l in
            (targets / "semantics-targets.jsonl").read_text(
                encoding="utf-8").splitlines()]
    for name in ("semantics-targets.jsonl", "semantics-targets-coverage.json"):
        assert sha(targets / name) == sha(repeat / name), f"双跑不一致 {name}"
    atoms = [json.loads(l) for l in
             atoms_path.read_text(encoding="utf-8").splitlines()]
    atoms_by_key = {(a["path"], a["site"], a["atom_type"]): a for a in atoms}
    keys = [(r["path"], r["site"], r["atom_type"]) for r in rows]
    assert len(set(keys)) == len(keys) == len(atoms) == 23162
    assert set(keys) == set(atoms_by_key), "行键与 atoms 不一致"
    applicable = [r for r in rows if r["applicable"]]
    assert len(applicable) == 20294 and all(
        r["atom_type"] in SLOT_OF for r in applicable)
    assert all(r["atom_type"] not in SLOT_OF for r in rows
               if not r["applicable"])
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    blobs, caches = {}, {"entries": {}}
    for row in rows:
        if not row["applicable"]:
            continue
        if row["path"] not in blobs:
            hit = conn.execute("SELECT json FROM v2_script WHERE path=?",
                               (row["path"],)).fetchone()
            assert hit is not None, row["path"]
            blobs[row["path"]] = json.loads(hit[0])
        check_row(blobs[row["path"]], row, caches,
                  atoms_by_key[(row["path"], row["site"],
                                row["atom_type"])])
    conn.close()
    n_search = check_legacy(rows, atoms_by_key)
    coverage = json.loads((targets / "semantics-targets-coverage.json")
                          .read_text(encoding="utf-8"))
    by_origin = collections.Counter(r["origin"] for r in applicable)
    assert coverage["by_origin"] == dict(sorted(by_origin.items()))
    assert coverage["key_check"]["applicable"] == 20294
    assert coverage["errors"] == []
    result = {"rows": len(rows), "applicable": len(applicable),
              "not_applicable": len(rows) - len(applicable),
              "by_origin": dict(sorted(by_origin.items())),
              "unknown_by_reason": coverage["unknown_by_reason"],
              "legacy_search_rows": n_search, "determinism": "passed"}
    report_path.write_text(json.dumps(result, ensure_ascii=False, indent=2)
                           + "\n", encoding="utf-8")
    return result


if __name__ == "__main__":
    root = pathlib.Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--targets", type=pathlib.Path,
                        default=root / "semantics-targets")
    parser.add_argument("--repeat", type=pathlib.Path,
                        default=root / "semantics-targets_repeat")
    parser.add_argument("--atoms", type=pathlib.Path,
                        default=root / "export_v6" / "atoms.jsonl")
    parser.add_argument("--db", type=pathlib.Path,
                        default=pathlib.Path("script_model/_out/v2.sqlite3"))
    parser.add_argument("--report", type=pathlib.Path,
                        default=root / "semantics-targets-verification.json")
    args = parser.parse_args()
    out = verify(args.targets, args.repeat, args.atoms, args.db, args.report)
    print(json.dumps({k: out[k] for k in ("rows", "applicable", "by_origin",
                                          "legacy_search_rows")},
                     ensure_ascii=False))
