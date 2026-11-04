"""Independent batch-five API, Pointer, protocol, baseline and determinism verification."""
import argparse
import collections
import json
import pathlib
import sqlite3

from verify_export_v4 import lines, raw_calls, resolve, sha
from verify_summon_groups import check_groups

NEW = {"SPECIAL_SUMMON": "SpecialSummon", "SPECIAL_SUMMON_STEP": "SpecialSummonStep",
       "SPECIAL_SUMMON_COMPLETE": "SpecialSummonComplete"}
FIELDS = ("target", "summon_type", "summoning_player", "recipient",
          "nocheck", "nolimit", "position", "zone")


def verify(baseline, exported, repeated, db_path):
    before = json.loads((baseline / "coverage.json").read_text(encoding="utf-8"))
    coverage = json.loads((exported / "coverage.json").read_text(encoding="utf-8"))
    atoms, gaps = lines(exported / "atoms.jsonl"), lines(exported / "gaps.jsonl")
    kept = b"".join(line for line in (exported / "atoms.jsonl").read_bytes().splitlines(True)
                    if json.loads(line)["atom_type"] not in NEW)
    assert kept == (baseline / "atoms.jsonl").read_bytes(), "old nine changed"
    kept_gaps = b"".join(line for line in (baseline / "gaps.jsonl").read_bytes().splitlines(True)
                         if json.loads(line).get("detail", {}).get("method") not in NEW.values())
    assert kept_gaps == (exported / "gaps.jsonl").read_bytes(), "unrelated gaps changed"
    for family in before["families"]:
        assert before["families"][family] == coverage["families"][family], family
        assert before["fields"][family] == coverage["fields"][family], family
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
        a, b = check_groups(script, path, by_path[path], groups_by_path[path])
        grouped_steps += a
        grouped_completes += b
    assert expected == actual, "raw summon APIs differ from exported candidates/events"
    assert protocol["step_sites_in_groups"] == grouped_steps
    assert protocol["complete_sites_in_groups"] == grouped_completes == len(protocol["groups"])
    unresolved = collections.Counter((a["path"], a["site"], a["summon_phase"], a["protocol_reason"])
                    for a in atoms if a.get("protocol_status") == "unresolved")
    assert unresolved == collections.Counter((r["path"], r["site"], r["phase"], r["reason"])
                                              for r in protocol["unresolved"])
    for phase, family in (("step", "SPECIAL_SUMMON_STEP"), ("complete", "SPECIAL_SUMMON_COMPLETE")):
        linked = grouped_steps if phase == "step" else grouped_completes
        assert protocol[f"unresolved_{phase}_sites"] + linked == sum(actual[family].values())
    assert protocol["actual_summon_count"] is None
    hashes = {name: {"sha256": sha(exported / name), "repeat_sha256": sha(repeated / name)}
              for name in ("atoms.jsonl", "gaps.jsonl", "coverage.json")}
    assert all(v["sha256"] == v["repeat_sha256"] for v in hashes.values())
    return {"rows": len(input_rows), "atoms": len(atoms), "gaps": len(gaps),
            "atoms_by_family": dict(collections.Counter(a["atom_type"] for a in atoms)),
            "gaps_by_kind": dict(collections.Counter(g["gap_kind"] for g in gaps)),
            "old_nine_records_and_ledgers_identical": True, "unrelated_gaps_identical": True,
            "raw_source_calls_match": {family: sum(n.values()) for family, n in actual.items()},
            "summon_parameters_roundtripped": expr_count, "source_groups_checked": grouped_completes,
            "step_sites_in_groups_checked": grouped_steps,
            "pointer_occurrences_checked": occurrences, "unique_pointers_checked": len(unique_sites),
            "protocol": {k: v for k, v in protocol.items() if k not in ("groups", "unresolved")},
            "record_accounting": coverage["record_accounting"], "rates": coverage["rates"],
            "evidence": coverage["reviewed_source_sites_check"],
            "determinism": {"status": "passed", "artifacts": hashes},
            "input_db_sha256": sha(db_path), "build_zip_hash": coverage["meta"]["build_zip_hash"],
            "source_hashes": {p.as_posix(): sha(p) for p in sorted(pathlib.Path(
                "script_model/wire").rglob("*.py"))}}


if __name__ == "__main__":
    root = pathlib.Path("script_model/docs/wire")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=pathlib.Path, default=root / "export_v4_final")
    parser.add_argument("--export", dest="exported", type=pathlib.Path, default=root / "export_v5")
    parser.add_argument("--repeat", type=pathlib.Path, default=root / "export_v5_repeat")
    parser.add_argument("--db", type=pathlib.Path, default=pathlib.Path("script_model/_out/v2.sqlite3"))
    parser.add_argument("--report", type=pathlib.Path, default=root / "export-v5-verification.json")
    args = parser.parse_args()
    report = verify(args.baseline, args.exported, args.repeat, args.db)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: report[key] for key in ("rows", "atoms", "gaps", "raw_source_calls_match",
        "summon_parameters_roundtripped", "source_groups_checked", "step_sites_in_groups_checked")},
        ensure_ascii=False))
