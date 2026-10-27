"""Completeness audit: conservative obligations and source accounting."""
import collections
import hashlib
import json
import pathlib
import sqlite3
import time

from .completeness_rows import card_rows, fold_card
from .completeness_scan import scan_script
from .completeness_inputs import prepare_inputs, emit_manifest
from .completeness_finish import finalize
from .completeness_dependencies import library_candidates
from .gate import DEFAULT_BUILD_ZIP_HASH, load_rows


def run_completeness(db, out, cards=None, expect_zip=DEFAULT_BUILD_ZIP_HASH,
                     lua_zip=None):
    if cards == []:
        return 2, "empty_selection"
    try:
        source, meta, error = load_rows(db, cards, expect_zip)
        if error:
            return 2, error if isinstance(error, str) else error[0]
        evidence, refs = prepare_inputs(source, meta, lua_zip)
    except (OSError, ValueError, KeyError, RuntimeError, sqlite3.Error) as exc:
        return 2, f"input_contract: {exc}"
    out = pathlib.Path(out)
    out.mkdir(parents=True, exist_ok=True)
    stats = collections.Counter()
    stats["started"] = time.time()
    library = {}
    for path, kind, _, _, blob in source:
        if kind == "lib":
            try:
                names = json.loads(blob).get("functions", {})
            except (ValueError, AttributeError):
                names = {}
            for name in names:
                library.setdefault(name, []).append(path)
    summaries, backlog = [], {}
    matrix = {"classes": {}, "rules": collections.Counter(),
              "lifecycle": collections.defaultdict(collections.Counter),
              "origins": collections.Counter(), "nonwired": [],
              "wired": [], "decl": [], "attrs": [], "creation": [],
              "record_creation": []}
    with (out / "node_ledger.jsonl").open("w", encoding="utf-8", newline="\n") as stream:
        for index, (path, kind, status, sha, blob) in enumerate(source):
            if index % 2000 == 0:
                print(f"completeness: {index}/{len(source)}", flush=True)
            try:
                doc = json.loads(blob)
                entries = card_rows(path, sha, doc, scan_script(doc), refs)
                summary = fold_card(path, kind, status, entries)
            except Exception as exc:
                stats["audit_failed"] += 1
                gid = "G-audit-" + hashlib.sha256(path.encode()).hexdigest()[:16]
                summary = {"path": path, "source_kind": kind,
                           "accounting_status": "incomplete",
                           "translation_status": "audit_failed",
                           "obligations_total": 0, "obligations_open": 0,
                           "class_counts": {}, "converter_status": status,
                           "gaps": [{"gap_id": gid, "obligation": "O-REPR-STRUCT",
                                     "ptr": None, "reason": type(exc).__name__}],
                           "lib_deps": []}
                summaries.append(summary)
                continue
            from .completeness_collect import collect
            collect(entries, matrix, backlog, stats)
            summary["_lib_candidates"] = library_candidates(entries, library)
            summary["lib_deps"] = sorted({p for c in summary["_lib_candidates"]
                                          for p in c["library_paths"]})
            for entry in entries:
                stream.write(json.dumps(entry, ensure_ascii=False) + "\n")
            summaries.append(summary)
    emit_manifest(out, evidence, source, library, summaries)
    return finalize(out, source, matrix, backlog, summaries, stats, evidence, db, cards)
