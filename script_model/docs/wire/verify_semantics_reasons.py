"""Independent REASON ledger verifier. No production imports; small-fixture core."""
import argparse
import json
import sqlite3
from pathlib import Path

from verify_reasons_contract import (check_coverage, check_row, jsonl, key, load_v7)
from verify_reasons_mirror import SLOTS, facts, resolve
from verify_reasons_tally import recount

ARTIFACTS = ("semantics-reasons.jsonl", "semantics-reasons-coverage.json")
EXPRS = {"DRAW", "LP_DAMAGE", "SEND_TO_GY", "BANISH", "SEND_TO_HAND", "SEND_TO_DECK"}


def replay(rows, baseline, db):
    by_key = {key(r): r for r in rows}
    assert len(rows) == len(by_key), "duplicate reason identity"
    assert set(by_key) == set(baseline), "v7 key domain"
    assert [key(r) for r in rows] == sorted(by_key), "record order"
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        blobs = dict(conn.execute("SELECT path,json FROM v2_script"))
    finally:
        conn.close()
    requested = {r[0] for r in baseline}
    assert requested <= set(blobs), "source missing requested paths"
    cache, checked, kinds = {}, set(), {}
    pointers, old_pointers = 0, 0
    for k, row in by_key.items():
        check_row(row)
        base = baseline[k]
        assert row["function"] == base["function"], "function mismatch"
        path, site, atom = k
        if path not in cache:
            cache[path] = json.loads(blobs[path])
        script = cache[path]
        reason, syntax, kind = facts(script, row)
        assert row["reason"] == reason, f"reason replay {k}"
        assert row["syntax"] == syntax, f"syntax replay {k}"
        checked.add(k)
        if atom not in SLOTS:
            continue
        kinds[k] = kind
        if reason["ptr"] is not None:
            resolve(script, reason["ptr"])
            pointers += 1
        for term in syntax["terms"]:
            node = resolve(script, term["ptr"])
            assert node["node"] == "ConstRef" and node["name"] == term["name"]
            assert term["ptr"] == reason["ptr"] or \
                term["ptr"].startswith(reason["ptr"] + "/"), "term subtree"
        for op in syntax["operators"]:
            node = resolve(script, op["ptr"])
            assert node["node"] == "BinOp" and node["op"] == op["op"]
            assert op["ptr"] == reason["ptr"] or \
                op["ptr"].startswith(reason["ptr"] + "/"), "operator subtree"
        if syntax["opaque_at"] is not None:
            resolve(script, syntax["opaque_at"])
        if atom == "SEARCH":
            peer = (path, site, "SEND_TO_HAND")
            assert peer in by_key, "SEARCH base record absent"
            assert reason == by_key[peer]["reason"] and syntax == by_key[peer]["syntax"], \
                "SEARCH/base facts mismatch"
            base = baseline[peer]
        if atom in EXPRS or atom == "SEARCH":
            assert "reason_expr" in base, "v7 missing reason_expr"
            assert reason["ptr"] == base["reason_expr"], "v7 reason pointer"
            old_pointers += 1
    assert checked == set(baseline), "incomplete replay requests"
    return kinds, pointers, old_pointers


def verify_core(art, repeat, v7, db):
    art, repeat, v7 = Path(art), Path(repeat), Path(v7)
    for name in ARTIFACTS:
        assert (art / name).read_bytes() == (repeat / name).read_bytes(), \
            f"double-run mismatch {name}"
    rows = jsonl(art / ARTIFACTS[0])
    original, baseline = load_v7(v7 / "atoms.jsonl")
    assert len(original) == len(rows), "v7 raw row count"
    kinds, pointers, old_pointers = replay(rows, baseline, db)
    ledger = recount(rows, kinds)
    coverage = json.loads((art / ARTIFACTS[1]).read_text(encoding="utf-8"))
    check_coverage(coverage, rows, ledger, db)
    return {"rows": len(rows), "applicable": sum(r["applicable"] for r in rows),
            "root_pointer_checks": pointers, "v7_pointer_checks": old_pointers,
            **ledger}


def verify(art, repeat, v7, db, report):
    result = verify_core(art, repeat, v7, db)
    assert (result["rows"], result["applicable"]) == (23162, 16472), "pool rows"
    assert result["root_pointer_checks"] == 16472, "pool root pointers"
    assert result["v7_pointer_checks"] == 13251, "pool old pointers"
    assert (result["unique_reason_pointers"], result["unique_term_pointers"]) == \
        (13471, 14641), "pool unique pointers"
    forms = {name: sum(b["syntax_forms"][name] for b in result["reasons"].values())
             for name in ("const", "composition", "opaque", "missing")}
    assert forms == dict(const=15531, composition=939, opaque=2, missing=0), "pool forms"
    Path(report).write_text(json.dumps(result, ensure_ascii=False, indent=2)
                            + "\n", encoding="utf-8")
    return result


if __name__ == "__main__":
    here = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--art", type=Path, default=here / "semantics-reasons")
    parser.add_argument("--repeat", type=Path, default=here / "semantics-reasons_repeat")
    parser.add_argument("--v7", type=Path, default=here / "export_v7")
    parser.add_argument("--db", type=Path, default=Path("script_model/_out/v2.sqlite3"))
    parser.add_argument("--report", type=Path, default=here / "semantics-reasons-verification.json")
    args = parser.parse_args()
    result = verify(args.art, args.repeat, args.v7, args.db, args.report)
    print(json.dumps({k: result[k] for k in ("rows", "applicable",
                      "root_pointer_checks", "v7_pointer_checks")}))
