"""Independent S2 target-source verification. 零生产导入。

核验面：行键与 v6 atoms 1:1（23,162；适用 20,294/不适用 2,868）；指针
回查（target_ptr=site/args/{slot}、witnesses、derivations）；来源语义
（select 见证须声明 API 且区域 ⊆ 声明位常量、handler_param 须有入口、
engine_value 须声明且带接收者者可证、unknown 理由非空）；SEARCH 行
legacy_search 三元组与冻结 atoms 逐条相等（复算偏移即红）；双跑 sha；
coverage 交叉核对。
"""
import argparse
import collections
import hashlib
import json
import pathlib
import sqlite3

from verify_semantics_proofs import anchored_entries, handlers_of, resolve

FAMILY_OF_ATOM = {"DESTROY": "Destroy", "SEND_TO_GY": "SendtoGrave",
                  "BANISH": "Remove", "SEND_TO_HAND": "SendtoHand",
                  "SEND_TO_DECK": "SendtoDeck", "SEARCH": "SendtoHand",
                  "SPECIAL_SUMMON": "SpecialSummon",
                  "SPECIAL_SUMMON_STEP": "SpecialSummonStep"}
SLOT_OF = {a: 0 for a in FAMILY_OF_ATOM}
SELECT_REGIONS = {"SelectMatchingCard": (3, 4), "SelectTarget": (3, 4),
                  "GetMatchingGroup": (2, 3), "GetFieldGroup": (1, 2)}
ENGINE_APIS = {"GetFirstTarget", "GetAttacker", "GetAttackTarget",
               "GetTargetsRelateToChain", "GetChainInfo", "GetFusionMaterial",
               "GetReleaseGroup", "CreateToken", "SelectFusionMaterial",
               "GetFirstMatchingCard", "GetDecktopGroup", "GetFieldCard"}
RECEIVER_APIS = {"GetHandler", "GetBattleTarget", "GetFirstCardTarget",
                 "GetEquipTarget"}
ENGINE_APIS |= RECEIVER_APIS
PROVABLE = {"select", "handler_param", "engine_value"}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _call_api(script, ptr):
    node = resolve(script, ptr)
    assert isinstance(node, dict) and node.get("node") == "Call", ptr
    callee = node.get("callee") or {}
    assert callee.get("node") == "Field" \
        and (callee.get("obj") or {}).get("id") == "Duel", ptr
    return node, callee.get("name")


def _consts_at(node, positions):
    out = set()
    args = node.get("args") or []
    for i in positions:
        if i < len(args) and isinstance(args[i], dict) \
                and args[i].get("node") == "ConstRef" \
                and str(args[i].get("name", "")).startswith("LOCATION_"):
            out.add(str(args[i]["name"])[9:])
    return out


def check_row(script, row, entry_cache):
    path = row["path"]
    if not row["applicable"]:
        assert row["origin"] is None \
            and row["unknown_reason"] == "not_applicable", path
        return
    assert row["atom_type"] in SLOT_OF, path
    slot = SLOT_OF[row["atom_type"]]
    node, api = _call_api(script, row["site"])
    assert api == FAMILY_OF_ATOM[row["atom_type"]], f"{path} {api}"
    if row["unknown_reason"] == "missing_argument":
        assert row.get("target_ptr") is None, path
        assert len(node.get("args") or []) <= slot, path
        return
    assert row.get("target_ptr") == f"{row['site']}/args/{slot}", \
        f"目标槽位指针不符 {path} {row.get('target_ptr')}"
    resolve(script, row["target_ptr"])
    for dptr in [p for d in row.get("derivations") or [] for p in
                 d.get("ptrs") or []]:
        resolve(script, dptr)
    if row["origin"] == "select":
        assert row["witnesses"], path
        for w in row["witnesses"]:
            wnode, wapi = _call_api(script, w)
            assert wapi in SELECT_REGIONS, f"{path} {wapi}"
            locs = _consts_at(wnode, SELECT_REGIONS[wapi])
            assert set(row["source_locations"]) <= locs, path
    elif row["origin"] == "handler_param":
        fn = row["function"]
        if (path, fn) not in entry_cache:
            fndef = (script.get("functions") or {}).get(fn) or {}
            direct = handlers_of(script).get(fn)
            anchored = anchored_entries(script, fn)
            entry_cache[(path, fn)] = (bool(direct or anchored),
                                       len(fndef.get("params") or []))
        have, n_params = entry_cache[(path, fn)]
        assert have, f"handler_param 无入口 {path} {fn}"
        assert row["param_index"] < n_params, path
    elif row["origin"] == "engine_value":
        assert row["engine_api"] in ENGINE_APIS, path
        for w in row.get("witnesses") or []:
            wnode = resolve(script, w)
            if wnode.get("node") == "Invoke":
                assert wnode.get("method") == row["engine_api"], path
            else:
                _n, wapi = _call_api(script, w)
                assert wapi == row["engine_api"], path
        recv = row.get("receiver")
        if row["engine_api"] in RECEIVER_APIS:
            assert recv is not None and recv["origin"] in PROVABLE, path
        else:
            assert recv is None, path
    else:
        assert row["origin"] == "unknown" and row["unknown_reason"], path


def check_legacy(rows, atoms_by_key):
    mismatch = []
    for r in rows:
        if r["atom_type"] != "SEARCH":
            continue
        frozen = atoms_by_key.get((r["path"], r["site"], r["atom_type"]))
        assert frozen is not None, r["path"]
        want = {k: frozen[k] for k in ("linkage", "source_locations", "via")}
        if r.get("legacy_search") != want:
            mismatch.append({"path": r["path"], "site": r["site"],
                             "recomputed": r.get("legacy_search"), "frozen": want})
    assert not mismatch, f"legacy 复算与冻结不符 {len(mismatch)} 条: " \
        f"{mismatch[:3]}"
    return sum(1 for r in rows if r["atom_type"] == "SEARCH")


def verify(targets, repeat, atoms_path, db_path, report_path):
    rows = [json.loads(l) for l in
            (targets / "semantics-targets.jsonl").read_text(
                encoding="utf-8").splitlines()]
    assert sha(targets / "semantics-targets.jsonl") \
        == sha(repeat / "semantics-targets.jsonl"), "双跑不一致"
    assert sha(targets / "semantics-targets-coverage.json") \
        == sha(repeat / "semantics-targets-coverage.json"), "coverage 双跑不一致"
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
    blobs, entry_cache = {}, {}
    for row in rows:
        if not row["applicable"]:
            continue
        path = row["path"]
        if path not in blobs:
            hit = conn.execute("SELECT json FROM v2_script WHERE path=?",
                               (path,)).fetchone()
            assert hit is not None, path
            blobs[path] = json.loads(hit[0])
        check_row(blobs[path], row, entry_cache)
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
              "legacy_search_rows": n_search,
              "determinism": "passed"}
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
