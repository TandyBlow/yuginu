"""Strict row/coverage shape, baseline uniqueness and source metadata checks."""
import json
import sqlite3
from pathlib import Path

from verify_reasons_mirror import SLOTS

ROW_KEYS = {"path", "site", "atom_type", "function", "applicable", "reason", "syntax"}
WHYS = {"non_const_leaf", "unsupported_operator", "call_or_invoke", "closure",
        "unsupported_node"}


def key(row):
    return tuple(row[k] for k in ("path", "site", "atom_type"))


def jsonl(path):
    return [json.loads(line) for line in
            Path(path).read_text(encoding="utf-8").splitlines()]


def load_v7(path):
    rows = jsonl(path)
    by_key = {key(r): r for r in rows}
    assert len(rows) == len(by_key), "v7 duplicate identity"
    return rows, by_key


def check_row(row):
    assert isinstance(row, dict) and set(row) == ROW_KEYS, "row keys"
    for field in ("path", "site", "atom_type", "function"):
        assert isinstance(row[field], str) and row[field], f"row {field}"
    assert type(row["applicable"]) is bool, "applicable type"
    assert row["applicable"] == (row["atom_type"] in SLOTS), "applicability"
    if not row["applicable"]:
        assert row["reason"] is None and row["syntax"] is None, "inapplicable facts"
        return
    reason, syntax = row["reason"], row["syntax"]
    assert isinstance(reason, dict) and set(reason) == {"value", "ptr", "lit"}
    assert reason["lit"] in {"const", "non_literal", "missing"}, "root state"
    if reason["lit"] == "const":
        assert isinstance(reason["value"], str) and reason["value"], "const value"
    else:
        assert reason["value"] is None, "nonconst value"
    if reason["lit"] == "missing":
        assert reason["ptr"] is None, "missing ptr"
    else:
        assert isinstance(reason["ptr"], str) and reason["ptr"], "root ptr"
    assert isinstance(syntax, dict) and set(syntax) == {
        "form", "terms", "operators", "why", "opaque_at"}, "syntax keys"
    form = syntax["form"]
    assert form in {"const", "composition", "opaque", "missing"}, "syntax form"
    assert isinstance(syntax["terms"], list), "terms type"
    assert isinstance(syntax["operators"], list), "operators type"
    for word in syntax["terms"]:
        assert isinstance(word, dict) and set(word) == {"name", "ptr"}, "term keys"
        assert all(isinstance(v, str) and v for v in word.values()), "term type"
    for op in syntax["operators"]:
        assert isinstance(op, dict) and set(op) == {"op", "ptr"}, "operator keys"
        assert op["op"] in {"+", "|"}, "operator symbol"
        assert isinstance(op["ptr"], str) and op["ptr"], "operator pointer"
    if form == "opaque":
        assert syntax["why"] in WHYS, "opaque why"
        assert isinstance(syntax["opaque_at"], str) and syntax["opaque_at"], "opaque ptr"
    else:
        assert syntax["why"] is None and syntax["opaque_at"] is None, "nonopaque why"
    if form in {"opaque", "missing"}:
        assert syntax["terms"] == syntax["operators"] == [], "partial syntax"
    elif form == "const":
        assert len(syntax["terms"]) == 1 and not syntax["operators"], "const syntax"
    else:
        assert syntax["operators"], "composition needs operators"
        assert len(syntax["terms"]) == len(syntax["operators"]) + 1, "tree closure"
    assert {"const": "const", "composition": "non_literal", "opaque": "non_literal",
            "missing": "missing"}[form] == reason["lit"], "root/form consistency"


def _strict_equal(got, want, label):
    """JSON equality with exact numeric/bool types and exact nested key sets."""
    assert type(got) is type(want), f"{label} type"
    if isinstance(want, dict):
        assert set(got) == set(want), f"{label} keys"
        for k in want:
            _strict_equal(got[k], want[k], label + "/" + k)
    elif isinstance(want, list):
        assert len(got) == len(want), f"{label} length"
        for g, w in zip(got, want):
            _strict_equal(g, w, label)
    else:
        assert got == want, f"{label} mismatch"


def check_coverage(coverage, rows, ledger, db):
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        meta = dict(conn.execute("SELECT key,value FROM meta"))
        count = conn.execute("SELECT count(*) FROM v2_script").fetchone()[0]
    finally:
        conn.close()
    assert str(meta.get("build_complete")) == "1", "source build_complete"
    assert isinstance(meta.get("build_zip_hash"), str) and meta["build_zip_hash"], \
        "source build_zip_hash"
    applicable = sum(r["applicable"] for r in rows)
    expected = {"schema_version": 1, "build_zip_hash": meta["build_zip_hash"],
                "input_rows": count, "rows": len(rows),
                "key_check": {"records": len(rows),
                              "unique_path_site_atom": len({key(r) for r in rows}),
                              "applicable": applicable,
                              "not_applicable": len(rows) - applicable},
                **ledger, "errors": []}
    _strict_equal(coverage, expected, "coverage")
