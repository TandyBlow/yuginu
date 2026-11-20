"""Independent batch-six verification: provenance release, preservation, determinism."""
import argparse
import collections
import json
import pathlib
import sqlite3

from verify_export_v4 import lines, raw_calls, resolve, sha
from verify_receiver_env_v6 import build_envs
from verify_summon_groups_v6 import check_groups

NEW = {"SPECIAL_SUMMON": "SpecialSummon",
       "SPECIAL_SUMMON_STEP": "SpecialSummonStep",
       "SPECIAL_SUMMON_COMPLETE": "SpecialSummonComplete"}
FIELDS = ("target", "summon_type", "summoning_player", "recipient",
          "nocheck", "nolimit", "position", "zone")
TARGETS = {"groups": 531, "steps_in_groups": 584, "completes_in_groups": 531,
           "conditional": 475, "looped": 79, "unresolved_steps": 273,
           "unresolved_completes": 254, "passed_native": 13742,
           "blocked_unprovable": 628, "blocked_user_value": 0,
           "invoke_barriers_released": 4549}


def handler_fns(script):
    out = set()
    for effect in script.get("effects") or []:
        for ref in (effect.get("handlers") or {}).values():
            if isinstance(ref, str) and ref.startswith("fn/"):
                out.add(ref[3:])
    return out


def assert_summon_records_stable(baseline_atoms, atoms, expected=6690):
    """v5→v6 summon 记录除三协议字段外逐字段一致（P1 验收断言，非声明）。"""
    proto = {"protocol_group", "protocol_status", "protocol_reason"}

    def key(record):
        return f'{record["path"]}#{record["site"]}'

    old = {key(r): r for r in baseline_atoms if r["atom_type"] in NEW}
    fresh = {key(r): r for r in atoms if r["atom_type"] in NEW}
    assert len(old) == len(fresh) == expected and set(old) == set(fresh), \
        "summon 记录集变化"
    for at, record in old.items():
        new = fresh[at]
        assert set(record) == set(new), at
        changed = {k for k in record if record[k] != new.get(k)}
        assert changed <= proto, f"{at} 非协议字段被改 {changed - proto}"
    return len(old)


def verify(baseline, exported, repeated, db_path):
    v5 = json.loads((baseline / "coverage.json").read_text(encoding="utf-8"))
    coverage = json.loads((exported / "coverage.json").read_text(encoding="utf-8"))
    atoms, gaps = lines(exported / "atoms.jsonl"), lines(exported / "gaps.jsonl")
    kept = b"".join(line for line in (exported / "atoms.jsonl").read_bytes().splitlines(True)
                    if json.loads(line)["atom_type"] not in NEW)
    kept_baseline = b"".join(line for line in (baseline / "atoms.jsonl").read_bytes().splitlines(True)
                             if json.loads(line)["atom_type"] not in NEW)
    assert kept == kept_baseline, "old nine changed"
    kept_gaps = b"".join(line for line in (baseline / "gaps.jsonl").read_bytes().splitlines(True)
                         if json.loads(line).get("detail", {}).get("method") not in NEW.values())
    assert kept_gaps == (exported / "gaps.jsonl").read_bytes(), "unrelated gaps changed"
    stable = assert_summon_records_stable(lines(baseline / "atoms.jsonl"), atoms)
    for family in v5["families"]:
        assert v5["families"][family] == coverage["families"][family], family
        if family in NEW:
            diff = {k for k in v5["fields"][family]
                    if v5["fields"][family].get(k) != coverage["fields"][family].get(k)}
            assert diff <= {"protocol_status"}, f"{family} fields {diff}"
        else:
            assert v5["fields"][family] == coverage["fields"][family], family
    assert sum(r["n_atoms"] for r in coverage["per_card"]) == len(atoms)
    assert sum(r["n_gaps"] for r in coverage["per_card"]) == len(gaps)
    assert not any(r["status"] == "error" for r in coverage["per_card"])
    expected = {family: collections.Counter() for family in NEW}
    actual = {family: collections.Counter((a["path"], a["site"]) for a in atoms
                                          if a["atom_type"] == family) for family in NEW}
    by_path, groups_by_path = collections.defaultdict(list), collections.defaultdict(list)
    for record in atoms + gaps:
        if record.get("site"):
            by_path[record["path"]].append(record)
    protocol = coverage["special_summon_protocol"]
    for group in protocol["groups"]:
        groups_by_path[group["path"]].append(group)
    assert len({g["id"] for g in protocol["groups"]}) == len(protocol["groups"])
    occurrences, expr_count, grouped_steps, grouped_completes = 0, 0, 0, 0
    unique_sites = set()
    with sqlite3.connect(db_path.resolve().as_uri() + "?mode=ro", uri=True) as db:
        input_rows = list(db.execute("SELECT path,kind,json FROM v2_script ORDER BY path"))
    assert {(r["path"], r["source_kind"]) for r in coverage["per_card"]} == \
        {(p, k) for p, k, _ in input_rows}
    assert len(coverage["per_card"]) == len(input_rows)
    for path, kind, blob in input_rows:
        script = json.loads(blob)
        roots = [("/top_body", script.get("top_body"))]
        for function, definition in script["functions"].items():
            token = function.replace("~", "~0").replace("/", "~1")
            roots.append((f"/functions/{token}/body", definition.get("body")))
        for pointer, node in roots:
            for method, site in raw_calls(node, pointer):
                for family, api in NEW.items():
                    if method == api:
                        expected[family][path, site] += 1
        for record in by_path[path]:
            node = resolve(script, record["site"])
            assert node["node"] in ("Call", "Invoke")
            occurrences += 1
            unique_sites.add((path, record["site"]))
            family = record.get("atom_type")
            if family not in NEW:
                continue
            assert node["callee"]["name"] == NEW[family] and record["source_kind"] == kind
            assert record["quantity"] is None and record["successful_summons"] is None
            assert record["sub_type"] == ""
            if record["summon_phase"] == "complete":
                assert record["record_role"] == "protocol_event"
            else:
                assert record["record_role"] == "action_candidate"
                for i, field in enumerate(FIELDS):
                    if i < len(node["args"]):
                        assert resolve(script, record[field + "_expr"]) == node["args"][i]
                        expr_count += 1
                    else:
                        assert record[field] is None and record[field + "_expr"] is None
        snaps = build_envs(script, handler_fns(script))
        steps, completes = check_groups(script, path, by_path[path],
                                        groups_by_path[path], snaps)
        grouped_steps += steps
        grouped_completes += completes
    assert expected == actual, "raw summon APIs differ from exported candidates/events"
    assert grouped_steps == TARGETS["steps_in_groups"]
    assert grouped_completes == TARGETS["completes_in_groups"] == len(protocol["groups"])
    for key, total in (("step_sites_in_groups", grouped_steps),
                       ("complete_sites_in_groups", grouped_completes)):
        assert protocol[key] == total == TARGETS[{"step_sites_in_groups": "steps_in_groups",
                                                  "complete_sites_in_groups":
                                                      "completes_in_groups"}[key]]
    assert protocol["source_groups"] == TARGETS["groups"] == len(protocol["groups"])
    assert protocol["conditional_groups"] == TARGETS["conditional"]
    assert protocol["looped_groups"] == TARGETS["looped"]
    assert protocol["unresolved_step_sites"] == TARGETS["unresolved_steps"]
    assert protocol["unresolved_complete_sites"] == TARGETS["unresolved_completes"]
    assert protocol["step_sites_in_groups"] + protocol["unresolved_step_sites"] == 857
    assert protocol["complete_sites_in_groups"] + protocol["unresolved_complete_sites"] == 785
    assert protocol["invoke_receiver"] == {
        "passed_native": TARGETS["passed_native"],
        "blocked_unprovable": TARGETS["blocked_unprovable"],
        "blocked_user_value": TARGETS["blocked_user_value"]}
    assert protocol["invoke_barriers_released"] == TARGETS["invoke_barriers_released"]
    unresolved = collections.Counter(
        (a["path"], a["site"], a["summon_phase"], a["protocol_reason"])
        for a in atoms if a.get("protocol_status") == "unresolved")
    assert unresolved == collections.Counter(
        (r["path"], r["site"], r["phase"], r["reason"]) for r in protocol["unresolved"])
    assert protocol["actual_summon_count"] is None
    v5_groups = {g["id"]: g for g in v5["special_summon_protocol"]["groups"]}
    for gid, old in v5_groups.items():
        fresh = next((g for g in protocol["groups"] if g["id"] == gid), None)
        assert fresh is not None and fresh["complete_site"] == old["complete_site"], gid
        assert set(old["step_sites"]) <= set(fresh["step_sites"]), gid
        assert fresh["conditional"] >= old["conditional"] and fresh["looped"] >= old["looped"]
    hashes = {name: {"sha256": sha(exported / name), "repeat_sha256": sha(repeated / name)}
              for name in ("atoms.jsonl", "gaps.jsonl", "coverage.json")}
    assert all(v["sha256"] == v["repeat_sha256"] for v in hashes.values())
    return {"rows": len(input_rows), "atoms": len(atoms), "gaps": len(gaps),
            "atoms_by_family": dict(collections.Counter(a["atom_type"] for a in atoms)),
            "gaps_by_kind": dict(collections.Counter(g["gap_kind"] for g in gaps)),
            "old_nine_records_and_ledgers_identical": True,
            "unrelated_gaps_identical": True,
            "summon_records_stable_non_protocol": stable,
            "raw_source_calls_match": {family: sum(n.values()) for family, n in actual.items()},
            "summon_parameters_roundtripped": expr_count,
            "targets_verified": TARGETS,
            "pointer_occurrences_checked": occurrences,
            "unique_pointers_checked": len(unique_sites),
            "protocol": {k: v for k, v in protocol.items()
                         if k not in ("groups", "unresolved")},
            "record_accounting": coverage["record_accounting"], "rates": coverage["rates"],
            "evidence": coverage["reviewed_source_sites_check"],
            "determinism": {"status": "passed", "artifacts": hashes},
            "input_db_sha256": sha(db_path), "build_zip_hash": coverage["meta"]["build_zip_hash"],
            "source_hashes": {p.as_posix(): sha(p) for p in sorted(pathlib.Path(
                "script_model/wire").rglob("*.py"))}}


if __name__ == "__main__":
    root = pathlib.Path("script_model/docs/wire")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=pathlib.Path, default=root / "export_v5")
    parser.add_argument("--export", dest="exported", type=pathlib.Path, default=root / "export_v6")
    parser.add_argument("--repeat", type=pathlib.Path, default=root / "export_v6_repeat")
    parser.add_argument("--db", type=pathlib.Path, default=pathlib.Path("script_model/_out/v2.sqlite3"))
    parser.add_argument("--report", type=pathlib.Path, default=root / "export-v6-verification.json")
    args = parser.parse_args()
    report = verify(args.baseline, args.exported, args.repeat, args.db)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: report[key] for key in ("rows", "atoms", "gaps", "raw_source_calls_match",
        "summon_parameters_roundtripped", "targets_verified")}, ensure_ascii=False))
