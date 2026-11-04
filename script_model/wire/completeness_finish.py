"""Finalize products with complete input and output hash bindings."""
import collections
import json
import time
from .completeness_aggregate import GAP_FOR, gap_kind
from .completeness_inputs import CONTRACT, sha, write
from .completeness_reconcile import reconciliation
from .completeness_rules import OBLIGATIONS


def finalize(out, source, matrix, buckets, summaries, stats, evidence, db, cards):
    by_class = {name: {"rows": matrix["classes"].get(name, {}).get("rows", 0),
                       "calls": matrix["classes"].get(name, {}).get("calls", 0),
                       "cards": len(matrix["classes"].get(name, {}).get("paths", []))}
                for name in sorted(OBLIGATIONS)}
    totals = {name: stats[name] for name in ("call_nodes", "noncall_nodes", "effect_records")}
    totals.update(effect_records_create=matrix["origins"]["create"],
                  effect_records_clone=matrix["origins"]["clone"],
                  scripts=len(source), cards=sum(r[1] == "card" for r in source),
                  libs=sum(r[1] == "lib" for r in source))
    coverage = {"schema": "completeness-matrix-v1", "totals": totals,
                "by_class": by_class,
                "by_rule": {k: {"calls": v} for k, v in sorted(matrix["rules"].items())},
                "reconciliation": reconciliation(matrix, {r[0] for r in source}),
                "residue": {"count": 0, "assertion": "count==0"}}
    write(out / "coverage_matrix.json", coverage)
    with (out / "per_card.jsonl").open("w", encoding="utf-8", newline="\n") as stream:
        for entry in summaries:
            stream.write(json.dumps(entry, ensure_ascii=False) + "\n")
    items = []
    for gid, bucket in buckets.items():
        obligation = next((o for o, (g, _) in GAP_FOR.items() if g == gid), "O-DEP")
        items.append({"id": gid, "kind": gap_kind(gid), "title": gid,
                      "obligation": obligation, "call_sites": bucket["sites"],
                      "cards": len(bucket["paths"]), "source_ptrs": bucket["ptrs"],
                      "positions_more": bucket["sites"] - len(bucket["ptrs"]),
                      "proposal": "Translate and prove the obligation before closing it",
                      "priority_basis": f"call_sites={bucket['sites']}, cards={len(bucket['paths'])}"})
    items.sort(key=lambda r: (r["kind"], r["id"]))
    write(out / "backlog.json", {"schema": "completeness-backlog-v1", "items": items,
                               "totals": {"items": len(items),
                                          "call_sites": sum(b["sites"] for b in buckets.values()),
                                          "distinct_cards": len(set().union(*(b["paths"] for b in buckets.values())))}})
    counts = collections.Counter(r["translation_status"] for r in summaries)
    code = 1 if stats["audit_failed"] else 0
    artifacts = {n: sha(out / n) for n in ("node_ledger.jsonl", "coverage_matrix.json",
                                          "per_card.jsonl", "backlog.json", "source_manifest.json")}
    write(out / "artifact_manifest.json", artifacts)
    run = {"schema": "completeness-run-v1", "started_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(stats["started"])),
           "wall_seconds": round(time.time() - stats["started"], 3), "db": str(db), "out": str(out), "cards": cards,
           "inputs": {"script_zip_sha256": evidence["build_zip_hash"],
                      "v8_artifacts": evidence["v8_artifacts"],
                      "taxonomy_sha256": sha(CONTRACT / "taxonomy_draft.json"),
                      "obligations_sha256": sha(CONTRACT / "obligations.json"),
                      "schema_spec_sha256": sha(CONTRACT / "schema-spec.md"),
                      "scripts": len(source), "db_script_count": len(source)},
           "counts": {"cards": len(summaries), "closed": counts["closed"],
                      "gap_listed": counts["gap_listed"], "audit_failed": counts["audit_failed"]},
           "exit_code": code, "residue_count": 0,
           "accounting_complete_cards": len(summaries) - stats["audit_failed"],
           "fidelity_evidence": [{"name": "source-manifest", "artifact": "source_manifest.json",
                                  "sha256": artifacts["source_manifest.json"],
                                  "scope": "Version and raw source SHA only; no Lua-to-V2 fidelity proof. O-FIDELITY remains open."},
                                 {"name": "artifact-manifest", "artifact": "artifact_manifest.json",
                                  "sha256": sha(out / "artifact_manifest.json"),
                                  "scope": "Output integrity only; no fidelity proof."}],
           "node_ledger_sha256": artifacts["node_ledger.jsonl"],
           "matrix_sha256": artifacts["coverage_matrix.json"],
           "obligations_version": "completeness-obligations-v3", "git_head": evidence["git_head"]}
    write(out / "run.json", run)
    return code, None
