"""Freeze manifests and hashes for reproducible independent experiments."""
import hashlib
import json
from pathlib import Path

from .core import HERE, R8_DIR, read_json, sha256_file, write_json


def sha256_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def jsonable(obj):
    return json.loads(json.dumps(obj, ensure_ascii=False, default=str))


def sha256_obj(obj):
    return sha256_text(json.dumps(jsonable(obj), sort_keys=True,
                                  ensure_ascii=True))


def source_hashes(root=None):
    root = Path(root or HERE)
    out = {}
    for p in sorted(root.glob("*.py")):
        out[p.name] = sha256_file(str(p))
    return out


def source_version(root=None):
    return sha256_obj(source_hashes(root))


def freeze(out_sub, spec, config, result_files=(), extra=None, root=None):
    out_dir = R8_DIR / str(out_sub)
    out_dir.mkdir(parents=True, exist_ok=True)
    files = {}
    for rel in result_files:
        p = Path(rel)
        if not p.is_absolute():
            p = out_dir / rel
        if p.exists():
            files[str(rel)] = sha256_file(str(p))
    manifest = {
        "schema": "r8_freeze_v1", "out_sub": str(out_sub),
        "source_hashes": source_hashes(root),
        "source_version": source_version(root),
        "spec_hash": sha256_obj(spec),
        "spec_deck_hash": sha256_obj({
            "deck": spec.get("deck"), "extra": spec.get("extra"),
            "hand": spec.get("hand")}),
        "config": jsonable(config), "config_hash": sha256_obj(config),
        "result_hashes": files, "extra": jsonable(extra or {}),
    }
    path = out_dir / "freeze_manifest.json"
    write_json(path, manifest)
    return {"path": str(path), "manifest": manifest,
            "sha256": sha256_file(str(path))}


def verify(manifest_path, check_source=True, root=None):
    manifest = read_json(str(manifest_path))
    errors = []
    if manifest.get("source_version") != source_version(root) and check_source:
        errors.append("source_version_mismatch")
    for name, digest in (manifest.get("source_hashes") or {}).items():
        p = Path(root or HERE) / name
        if not p.exists() or sha256_file(str(p)) != digest:
            if check_source:
                errors.append(f"source_changed:{name}")
    out_dir = Path(manifest_path).parent
    for rel, digest in (manifest.get("result_hashes") or {}).items():
        p = Path(rel) if Path(rel).is_absolute() else out_dir / rel
        if not p.exists() or sha256_file(str(p)) != digest:
            errors.append(f"result_changed:{rel}")
    return {"ok": not errors, "errors": sorted(set(errors)),
            "manifest": manifest}


def freeze_independent(out_sub, spec, config, extra=None):
    out_dir = R8_DIR / str(out_sub)
    rels = []
    if out_dir.exists():
        rels = [str(p.relative_to(out_dir)).replace("\\", "/")
                for p in out_dir.rglob("*.json")
                if p.name != "freeze_manifest.json"]
    return freeze(out_sub, spec, config, rels, extra=extra)
