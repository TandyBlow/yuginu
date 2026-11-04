"""Independent batch-four ledger/Pointer/baseline/determinism verification (repo cwd)."""
import argparse
import collections
import hashlib
import json
import pathlib
import sqlite3

NEW = {"SEND_TO_HAND": "SendtoHand", "SEND_TO_DECK": "SendtoDeck"}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def lines(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def resolve(doc, pointer):
    for token in pointer.split("/")[1:]:
        token = token.replace("~1", "/").replace("~0", "~")
        doc = doc[int(token)] if isinstance(doc, list) else doc[token]
    return doc


def raw_calls(node, pointer):
    if isinstance(node, list):
        for index, value in enumerate(node):
            yield from raw_calls(value, f"{pointer}/{index}")
    elif isinstance(node, dict):
        callee = node.get("callee") or {}
        method = callee.get("name") if node.get("node") == "Call" else node.get("method")
        obj = callee.get("obj") if node.get("node") == "Call" else node.get("obj")
        if node.get("node") in ("Call", "Invoke") and (obj or {}).get("id") == "Duel":
            yield method, pointer
        for key, value in node.items():
            token = key.replace("~", "~0").replace("/", "~1")
            yield from raw_calls(value, f"{pointer}/{token}")


def verify(baseline, exported, repeated, db_path):
    before = json.loads((baseline / "coverage.json").read_text(encoding="utf-8"))
    coverage = json.loads((exported / "coverage.json").read_text(encoding="utf-8"))
    atoms, gaps = lines(exported / "atoms.jsonl"), lines(exported / "gaps.jsonl")
    kept = b"".join(line for line in (exported / "atoms.jsonl").read_bytes().splitlines(True)
                    if json.loads(line)["atom_type"] not in NEW)
    assert kept == (baseline / "atoms.jsonl").read_bytes(), "old seven atoms changed"
    kept_gaps = b"".join(line for line in (baseline / "gaps.jsonl").read_bytes().splitlines(True)
                         if json.loads(line).get("detail", {}).get("method") != "SendtoDeck")
    assert kept_gaps == (exported / "gaps.jsonl").read_bytes(), "unrelated gaps changed"
    for family in before["families"]:
        assert before["families"][family] == coverage["families"][family], family
        assert before["fields"][family] == coverage["fields"][family], family
    rows = coverage["per_card"]
    assert sum(r["n_atoms"] for r in rows) == len(atoms)
    assert sum(r["n_gaps"] for r in rows) == len(gaps)
    assert not any(r["status"] == "error" for r in rows)
    actual = {family: collections.Counter((a["path"], a["site"]) for a in atoms
                                          if a["atom_type"] == family) for family in NEW}
    searches = {(a["path"], a["site"]) for a in atoms if a["atom_type"] == "SEARCH"}
    for atom in atoms:
        if atom["atom_type"] == "SEND_TO_HAND":
            assert atom["overlaps_with"] == (["SEARCH"] if (atom["path"], atom["site"])
                                            in searches else [])
    by_path = collections.defaultdict(list)
    for record in atoms + gaps:
        if record.get("site"):
            by_path[record["path"]].append(record)
    expected = {family: collections.Counter() for family in NEW}
    site_occurrences, parameter_count, unique_sites = 0, 0, set()
    with sqlite3.connect(db_path.resolve().as_uri() + "?mode=ro", uri=True) as db:
        input_rows = list(db.execute("SELECT path,kind,json FROM v2_script ORDER BY path"))
    assert {(r["path"], r["source_kind"]) for r in rows} == {(p, k) for p, k, _ in input_rows}
    assert len(rows) == len(input_rows)
    for path, kind, blob in input_rows:
        script = json.loads(blob)
        roots = [("/top_body", script.get("top_body"))]
        for fn, definition in script["functions"].items():
            token = fn.replace("~", "~0").replace("/", "~1")
            roots.append((f"/functions/{token}/body", definition.get("body")))
        for pointer, node in roots:
            for method, site in raw_calls(node, pointer):
                for family, api in NEW.items():
                    if method == api:
                        expected[family][path, site] += 1
        for record in by_path[path]:
            source = resolve(script, record["site"])
            assert source["node"] in ("Call", "Invoke")
            unique_sites.add((path, record["site"]))
            site_occurrences += 1
            family = record.get("atom_type")
            if family not in NEW:
                continue
            assert source["callee"]["name"] == NEW[family]
            assert record["source_kind"] == kind
            assert record["quantity"] is None and record["sub_type"] == ""
            slots = {"target_expr": 0, "recipient_expr": 1, "reason_expr": 2}
            if family == "SEND_TO_DECK":
                slots.update(sequence_expr=2, reason_expr=3)
            for field, index in slots.items():
                if index < len(source["args"]):
                    assert resolve(script, record[field]) == source["args"][index]
                    parameter_count += 1
                else:
                    assert record[field] is None
    assert expected == actual, "raw source transfer calls do not match candidates"
    hashes = {name: {"sha256": sha(exported / name), "repeat_sha256": sha(repeated / name)}
              for name in ("atoms.jsonl", "gaps.jsonl", "coverage.json")}
    assert all(v["sha256"] == v["repeat_sha256"] for v in hashes.values())
    return {
        "rows": len(rows), "atoms": len(atoms), "gaps": len(gaps),
        "atoms_by_family": dict(collections.Counter(a["atom_type"] for a in atoms)),
        "gaps_by_kind": dict(collections.Counter(g["gap_kind"] for g in gaps)),
        "old_seven_atoms_and_ledgers_unchanged": True, "unrelated_gaps_unchanged": True,
        "raw_transfer_calls_match": {family: sum(c.values()) for family, c in actual.items()},
        "sites_roundtripped_including_shared_records": site_occurrences,
        "unique_sites_roundtripped": len(unique_sites),
        "transfer_parameters_roundtripped": parameter_count,
        "record_accounting": coverage["record_accounting"], "rates": coverage["rates"],
        "statuses": dict(collections.Counter(r["status"] for r in rows)),
        "evidence": coverage["reviewed_source_sites_check"],
        "transfer_fields": {family: coverage["fields"][family] for family in NEW},
        "determinism": {"status": "passed", "artifacts": hashes},
        "input_db_sha256": sha(db_path), "build_zip_hash": coverage["meta"]["build_zip_hash"],
        "source_hashes": {p.as_posix(): sha(p) for p in sorted(pathlib.Path(
            "script_model/wire").rglob("*.py"))},
    }


if __name__ == "__main__":
    root = pathlib.Path("script_model/docs/wire")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=pathlib.Path, default=root / "export_v3")
    parser.add_argument("--export", dest="exported", type=pathlib.Path, default=root / "export_v4_final")
    parser.add_argument("--repeat", type=pathlib.Path, default=root / "export_v4_final_repeat")
    parser.add_argument("--db", type=pathlib.Path, default=pathlib.Path("script_model/_out/v2.sqlite3"))
    parser.add_argument("--report", type=pathlib.Path, default=root / "export-v4-final-verification.json")
    args = parser.parse_args()
    report = verify(args.baseline, args.exported, args.repeat, args.db)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: report[key] for key in ("rows", "atoms", "gaps", "record_accounting",
        "raw_transfer_calls_match", "transfer_parameters_roundtripped")}, ensure_ascii=False))
