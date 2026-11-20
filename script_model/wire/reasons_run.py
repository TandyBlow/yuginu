"""DB-only REASON ledger driver, with atomic per-script record commits."""
import json
from pathlib import Path

from .gate import DEFAULT_BUILD_ZIP_HASH, load_rows, sanitize
from .reasons import record_facts
from .reasons_tally import tally
from .semantics import _records

ARTIFACTS = ("semantics-reasons.jsonl", "semantics-reasons-coverage.json")


def run_reasons(db, out, expect_zip=DEFAULT_BUILD_ZIP_HASH):
    sources, meta, failed = load_rows(db, None, expect_zip)
    if failed:
        return 2, failed if isinstance(failed, str) else failed[0]
    committed, errors = [], []
    for path, _kind, _status, _sha, blob in sources:
        try:
            script = json.loads(blob)
            if not isinstance(script, dict):
                raise ValueError("script_not_object")
            pending = []
            for record in _records(script):
                row, root_kind = record_facts(script, record)
                row = {"path": path, **row}
                pending.append((row, root_kind))
            committed.extend(pending)
        except Exception as exc:
            errors.append({"path": path, "error": sanitize(
                f"{type(exc).__name__}: {exc}",
                [(str(db), "<db>"), (str(out), "<out>")])})
    committed.sort(key=lambda pair: tuple(pair[0][k] for k in
                                         ("path", "site", "atom_type")))
    rows = [row for row, _kind in committed]
    keys = {(r["path"], r["site"], r["atom_type"]) for r in rows}
    assert len(keys) == len(rows), "duplicate REASON record identity"
    applicable = sum(r["applicable"] for r in rows)
    coverage = {"schema_version": 1,
                "build_zip_hash": meta.get("build_zip_hash"),
                "input_rows": len(sources), "rows": len(rows),
                "key_check": {"records": len(rows),
                              "unique_path_site_atom": len(keys),
                              "applicable": applicable,
                              "not_applicable": len(rows) - applicable},
                **tally(rows, [kind for _row, kind in committed]),
                "errors": errors}
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    with (out / ARTIFACTS[0]).open("w", encoding="utf-8", newline="\n") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    (out / ARTIFACTS[1]).write_text(
        json.dumps(coverage, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"reasons rows={len(rows)} errors={len(errors)}")
    return (1 if errors else 0), None
