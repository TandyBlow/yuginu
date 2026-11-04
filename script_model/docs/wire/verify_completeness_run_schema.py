"""Validate each run independently, including its environment and evidence objects."""
import math
import re

RUN_KEYS = ["schema", "started_at", "wall_seconds", "db", "out", "cards", "inputs", "counts",
            "exit_code", "residue_count", "accounting_complete_cards", "fidelity_evidence",
            "node_ledger_sha256", "matrix_sha256", "obligations_version", "git_head"]
INPUT_KEYS = ["script_zip_sha256", "v8_artifacts", "taxonomy_sha256", "obligations_sha256",
              "schema_spec_sha256", "scripts", "db_script_count"]
V8_KEYS = ["atoms.jsonl", "gaps.jsonl", "guards.jsonl", "coverage.json", "run.json"]
EVIDENCE = [
    ("source-manifest", "source_manifest.json",
     "Version and raw source SHA only; no Lua-to-V2 fidelity proof. O-FIDELITY remains open."),
    ("artifact-manifest", "artifact_manifest.json", "Output integrity only; no fidelity proof.")]


def keys(value, expected, label):
    assert type(value) is dict and list(value) == expected, f"{label}: keys/order"


def digest(value, label):
    assert type(value) is str and re.fullmatch("[a-f0-9]{64}", value), f"{label}: SHA type/value"


def integer(value, label):
    assert type(value) is int and value >= 0, f"{label}: integer type/value"


def validate_run_shape(run, label):
    keys(run, RUN_KEYS, label)
    for name in ("schema", "started_at", "db", "out", "obligations_version", "git_head"):
        assert type(run[name]) is str and run[name].strip(), f"{label}: string {name}"
    wall = run["wall_seconds"]
    assert type(wall) in (int, float) and math.isfinite(wall) and wall >= 0, f"{label}: wall_seconds type/value"
    assert run["cards"] is None, f"{label}: full-pool cards"
    for name in ("exit_code", "residue_count", "accounting_complete_cards"):
        integer(run[name], label + ": " + name)
    assert run["exit_code"] in (0, 1, 2), f"{label}: exit_code range"
    keys(run["counts"], ["cards", "closed", "gap_listed", "audit_failed"], label + ": counts")
    for name, value in run["counts"].items():
        integer(value, label + ": counts." + name)
    keys(run["inputs"], INPUT_KEYS, label + ": inputs")
    for name in ("script_zip_sha256", "taxonomy_sha256", "obligations_sha256", "schema_spec_sha256"):
        digest(run["inputs"][name], label + ": inputs." + name)
    for name in ("scripts", "db_script_count"):
        integer(run["inputs"][name], label + ": inputs." + name)
    keys(run["inputs"]["v8_artifacts"], V8_KEYS, label + ": inputs.v8_artifacts")
    for name, value in run["inputs"]["v8_artifacts"].items():
        digest(value, label + ": inputs.v8_artifacts." + name)
    for name in ("node_ledger_sha256", "matrix_sha256"):
        digest(run[name], label + ": " + name)
    evidence = run["fidelity_evidence"]
    assert type(evidence) is list and len(evidence) == 2, f"{label}: fidelity_evidence entries"
    for i, (entry, (name, artifact, scope)) in enumerate(zip(evidence, EVIDENCE)):
        prefix = f"{label}: fidelity_evidence/{i}"
        keys(entry, ["name", "artifact", "sha256", "scope"], prefix)
        for field in ("name", "artifact", "scope"):
            assert type(entry[field]) is str and entry[field].strip(), f"{prefix}: string {field}"
        digest(entry["sha256"], prefix)
        assert (entry["name"], entry["artifact"], entry["scope"]) == (name, artifact, scope), f"{prefix}: evidence role/scope"
