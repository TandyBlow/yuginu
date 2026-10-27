"""Exact types, version/source bindings, artifact integrity and repeatability."""
import collections
import hashlib
import json
import pathlib
import re
import zipfile
from verify_completeness_source import CONTRACT, HERE, ROOT, sha, read, equal

RUN_KEYS = ["schema", "started_at", "wall_seconds", "db", "out", "cards", "inputs", "counts",
            "exit_code", "residue_count", "accounting_complete_cards", "fidelity_evidence",
            "node_ledger_sha256", "matrix_sha256", "obligations_version", "git_head"]
ARTIFACTS = ("node_ledger.jsonl", "coverage_matrix.json", "per_card.jsonl", "backlog.json", "source_manifest.json")


def check_inputs(out, rows, meta, lua_zip):
    run, manifest = read(out / "run.json"), read(out / "source_manifest.json")
    assert meta["build_complete"] == "1", "incomplete database"
    assert meta["build_zip_hash"] == run["inputs"]["script_zip_sha256"] == manifest["build_zip_hash"], "source version"
    expected = [{"path": p, "kind": k, "status": s, "source_sha256": h,
                 "v2_sha256": hashlib.sha256(blob.encode("utf-8")).hexdigest()}
                for p, k, s, h, blob in rows]
    equal(manifest["scripts"], expected, "source manifest vs raw database JSON/SHA/path set")
    equal(manifest["contract_files"], read(CONTRACT / "manifest.json"), "frozen spec identity")
    equal(manifest["v8_artifacts"], read(CONTRACT / "v8.json"), "v8 input identity")
    assert type(manifest["lua_bytes_checked"]) is bool
    producer = {p.name: sha(p) for p in sorted((ROOT / "script_model/wire").glob("completeness_*.py"))}
    equal(manifest["producer_files"], producer, "producer source snapshot")
    for path, _, _, digest, blob in rows:
        doc = json.loads(blob)
        if doc.get("source"):
            assert doc["source"]["path"] == path and doc["source"]["sha256"] == digest, "document SourceRef mismatch"
            if doc["source"].get("zip_sha256"):
                assert doc["source"]["zip_sha256"] == manifest["build_zip_hash"], "document source version"
    if lua_zip:
        assert sha(lua_zip) == manifest["build_zip_hash"], "Lua archive version"
        with zipfile.ZipFile(lua_zip) as archive:
            for path, _, _, digest, _ in rows:
                assert hashlib.sha256(archive.read(path)).hexdigest() == digest, f"raw Lua SHA {path}"
    actual = read(out / "artifact_manifest.json")
    equal(actual, {n: sha(out / n) for n in ARTIFACTS}, "artifact integrity")
    for entry in run["fidelity_evidence"]:
        assert entry["artifact"] in ("source_manifest.json", "artifact_manifest.json"), "unrecognized evidence"
        assert sha(out / entry["artifact"]) == entry["sha256"], "evidence integrity"


def check_run(out, rows, summaries, repeat):
    run = read(out / "run.json")
    assert list(run) == RUN_KEYS, "run keys/order"
    for key in ("schema", "started_at", "db", "out", "obligations_version", "git_head"):
        assert type(run[key]) is str and run[key], f"run string {key}"
    assert type(run["wall_seconds"]) in (int, float) and run["wall_seconds"] >= 0
    assert run["cards"] is None, "CLI full-pool contract"
    for key in ("exit_code", "residue_count", "accounting_complete_cards"):
        assert type(run[key]) is int, f"run integer {key}"
    equal(run["schema"], "completeness-run-v1", "run schema")
    equal(run["obligations_version"], "completeness-obligations-v3", "obligations version")
    counts = collections.Counter(s["translation_status"] for s in summaries)
    equal(run["counts"], {"cards": len(rows), "closed": counts["closed"],
                          "gap_listed": counts["gap_listed"], "audit_failed": 0}, "run verdicts")
    assert run["exit_code"] == 0 and run["residue_count"] == 0
    assert run["accounting_complete_cards"] == len(rows)
    manifest = read(out / "source_manifest.json")
    equal(manifest["git_head"], run["git_head"], "producer source commit")
    for name in ("node_ledger_sha256", "matrix_sha256"):
        assert type(run[name]) is str and re.fullmatch("[a-f0-9]{64}", run[name])
    equal(run["node_ledger_sha256"], sha(out / "node_ledger.jsonl"), "ledger SHA")
    equal(run["matrix_sha256"], sha(out / "coverage_matrix.json"), "matrix SHA")
    inputs = run["inputs"]
    equal(inputs, {"script_zip_sha256": manifest["build_zip_hash"],
                   "v8_artifacts": read(CONTRACT / "v8.json"),
                   "taxonomy_sha256": sha(CONTRACT / "taxonomy_draft.json"),
                   "obligations_sha256": sha(CONTRACT / "obligations.json"),
                   "schema_spec_sha256": sha(CONTRACT / "schema-spec.md"),
                   "scripts": len(rows), "db_script_count": len(rows)}, "run input contract")
    library = {fn: p for p, k, _, _, blob in rows if k == "lib" for fn in json.loads(blob).get("functions", {})}
    equal(manifest["library_symbols"], dict(sorted(library.items())), "library target symbols")
    equal(manifest["library_open_dependencies"], {s["path"]: s["lib_deps"] for s in summaries if s["lib_deps"]}, "library gaps propagated")
    if repeat:
        repeat = pathlib.Path(repeat)
        for name in ARTIFACTS + ("artifact_manifest.json",):
            assert sha(out / name) == sha(repeat / name), f"repeat bytes {name}"
        other = read(repeat / "run.json")
        for name in RUN_KEYS:
            if name not in ("started_at", "wall_seconds", "db", "out"):
                equal(run[name], other[name], f"repeat run stable {name}")
