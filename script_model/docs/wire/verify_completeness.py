"""Full audit verification, independent traversal/folding, zero production imports."""
import argparse
import itertools
import json
import pathlib
import sqlite3
from verify_completeness_source import scan, equal, read, frozen_classifier, atom_refs
from verify_completeness_rows import check_row
from verify_completeness_fold import start, consume, check_card, check_backlog, check_matrix
from verify_completeness_reconcile import reconcile
from verify_completeness_contract import check_inputs, check_run
from verify_completeness_dependencies import library_symbols


def verify(out, db, lua_zip=None, repeat=None):
    out = pathlib.Path(out)
    classifier, catalog = frozen_classifier()
    refs = atom_refs()
    with sqlite3.connect(f"file:{pathlib.Path(db).resolve().as_posix()}?mode=ro", uri=True) as connection:
        meta = dict(connection.execute("SELECT key,value FROM meta"))
        source = connection.execute("SELECT path,kind,status,sha256,json FROM v2_script ORDER BY path").fetchall()
    check_inputs(out, source, meta, lua_zip)
    library = library_symbols(source)
    state, summaries, node_total = start(), [], 0
    with (out / "node_ledger.jsonl").open(encoding="utf-8") as ledger, (out / "per_card.jsonl").open(encoding="utf-8") as cards:
        groups = iter(itertools.groupby((json.loads(line) for line in ledger), key=lambda r: r["path"]))
        current = next(groups, None)
        for index, item in enumerate(source):
            p, _, _, digest, blob = item
            if index % 2000 == 0:
                print(f"verify-completeness: {index}/{len(source)}", flush=True)
            card = json.loads(next(cards))
            assert card["path"] == p, f"per_card order or missing card {p}"
            rows = list(current[1]) if current and current[0] == p else []
            if current and current[0] == p:
                current = next(groups, None)
            assert card["translation_status"] != "audit_failed", f"audit_failed requires investigation: {p}"
            nodes = scan(json.loads(blob))
            equal([(r["ptr"], r["node_kind"]) for r in rows],
                  [(ptr, n[0]) for ptr, n in nodes.items()], f"node set/order/duplicates: {p}")
            for row in rows:
                check_row(row, p, digest, row["ptr"], nodes[row["ptr"]], nodes, classifier, catalog, refs)
            candidates = check_card(card, rows, item, library)
            consume(rows, state)
            node_total += len(rows)
            summary = {k: card[k] for k in ("path", "translation_status", "lib_deps")}
            summary["_lib_candidates"] = candidates
            summaries.append(summary)
        assert current is None, "extra ledger paths"
        assert next(cards, None) is None, "extra per_card rows"
    check_backlog(read(out / "backlog.json"), state)
    reconciliation = reconcile(state, {r[0] for r in source})
    check_matrix(read(out / "coverage_matrix.json"), state, source, catalog, reconciliation)
    check_run(out, source, summaries, repeat)
    return {"scripts": len(source), "nodes": node_total, "accounting": "complete",
            "closed": sum(s["translation_status"] == "closed" for s in summaries),
            "gap_listed": sum(s["translation_status"] == "gap_listed" for s in summaries),
            "audit_failed": 0}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True)
    parser.add_argument("--db", default="script_model/_out/v2.sqlite3")
    parser.add_argument("--lua-zip")
    parser.add_argument("--repeat")
    parser.add_argument("--report")
    args = parser.parse_args()
    result = verify(args.out, args.db, args.lua_zip, args.repeat)
    if args.report:
        pathlib.Path(args.report).write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(result))
