"""Validate frozen taxonomy and sources before producing any audit artifact."""
import hashlib
import json
import pathlib
import subprocess
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
CONTRACT = ROOT / "script_model/docs/wire/completeness_contract"
V8 = ROOT / "script_model/docs/wire/export_v8"
V8_NAMES = ("atoms.jsonl", "gaps.jsonl", "guards.jsonl", "coverage.json", "run.json")


def sha(path):
    digest = hashlib.sha256()
    with pathlib.Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write(path, value):
    pathlib.Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=1)
                                  + "\n", encoding="utf-8", newline="\n")


def prepare_inputs(rows, meta, lua_zip):
    manifest = json.loads((CONTRACT / "manifest.json").read_text(encoding="utf-8"))
    for name, expected in manifest.items():
        if sha(CONTRACT / name) != expected:
            raise ValueError(f"frozen_contract_drift: {name}")
    zip_hash = meta["build_zip_hash"]
    for path, _, _, digest, blob in rows:
        header = json.loads(blob).get("source")
        if header and (header.get("path") != path or header.get("sha256") != digest
                       or header.get("zip_sha256", zip_hash) != zip_hash):
            raise ValueError(f"document_source_mismatch: {path}")
    frozen_v8 = json.loads((CONTRACT / "v8.json").read_text(encoding="utf-8"))
    for name, digest in frozen_v8.items():
        if sha(V8 / name) != digest:
            raise ValueError(f"frozen_v8_drift: {name}")
    if lua_zip:
        if sha(lua_zip) != zip_hash:
            raise ValueError("lua_zip_version_mismatch")
        with zipfile.ZipFile(lua_zip) as archive:
            for path, _, _, digest, _ in rows:
                if hashlib.sha256(archive.read(path)).hexdigest() != digest:
                    raise ValueError(f"lua_source_sha_mismatch: {path}")
    refs = {}
    with (V8 / "atoms.jsonl").open(encoding="utf-8") as stream:
        for line in stream:
            atom = json.loads(line)
            refs.setdefault((atom["path"], atom["site"]), []).append(
                {"path": atom["path"], "site": atom["site"],
                 "atom_type": atom["atom_type"], "function": atom["function"],
                 "script_sha256": atom["script_sha256"],
                 "relation": "action"})
    for values in refs.values():
        values.sort(key=lambda r: r["atom_type"])
    evidence = {"build_zip_hash": zip_hash, "lua_bytes_checked": bool(lua_zip),
                "contract_files": manifest,
                "v8_artifacts": {n: sha(V8 / n) for n in V8_NAMES},
                "git_head": subprocess.check_output(
                    ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()}
    return evidence, refs


def emit_manifest(out, evidence, rows, library, summaries):
    """Hash raw V2 JSON separately from source SHA: source deletions cannot hide."""
    evidence["scripts"] = [
        {"path": p, "kind": k, "status": s, "source_sha256": digest,
         "v2_sha256": hashlib.sha256(blob.encode("utf-8")).hexdigest()}
        for p, k, s, digest, blob in rows]
    evidence["library_symbols"] = dict(sorted(library.items()))
    evidence["library_open_dependencies"] = {
        entry["path"]: entry["lib_deps"] for entry in summaries
        if entry["lib_deps"]}
    evidence["library_dependency_candidates"] = {}
    for entry in summaries:
        candidates = entry.pop("_lib_candidates", [])
        if candidates:
            evidence["library_dependency_candidates"][entry["path"]] = candidates
    evidence["producer_files"] = {p.name: sha(p) for p in
                                    sorted((ROOT / "script_model/wire").glob("completeness_*.py"))}
    write(out / "source_manifest.json", evidence)
