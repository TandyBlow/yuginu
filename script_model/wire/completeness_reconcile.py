"""Reconcile source occurrences without conflating lifecycle counting units."""
import collections
import json
from .completeness_inputs import V8


def declarations(source, attrs):
    result = []
    for method in sorted({r[3] for r in source + attrs}):
        available = collections.defaultdict(list)
        for path, span, ptr, name in attrs:
            if name == method:
                available[(path, span)].append(ptr)
        matched, extra = 0, []
        for path, span, ptr, name in source:
            if name != method:
                continue
            if available.get((path, span)):
                available[(path, span)].pop(0)
                matched += 1
            else:
                extra.append(f"{path}#{ptr}")
        attr_extra = [f"{path}#{ptr}" for (path, _), pointers in available.items() for ptr in pointers]
        result.append({"set": method, "source": sum(r[3] == method for r in source),
                       "attrs": sum(r[3] == method for r in attrs), "matched": matched,
                       "unmatched_source": len(extra), "unmatched_attrs": len(attr_extra),
                       "unmatched_source_positions": extra[:40],
                       "positions_more": max(0, len(extra) - 40)})
    return result


def reconciliation(matrix, paths):
    atoms, gaps = [], []
    with (V8 / "atoms.jsonl").open(encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            if row["path"] in paths:
                atoms.append((row["path"], row["site"], row["atom_type"]))
    with (V8 / "gaps.jsonl").open(encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            if row["path"] in paths and row["gap_kind"] == "unsupported_call":
                gaps.append((row["path"], row["site"]))
    sites = {(p, s) for p, s, _ in atoms}
    wired = {(p, s) for p, s, _ in matrix["wired"]}
    scan = {(p, s) for p, s, _ in matrix["nonwired"]}
    gap_sites = set(gaps)
    related = {(r["path"], p) for r in matrix["record_creation"] for p in r["source_candidates"]}
    return {"wired_tree_calls": len(wired), "wired_v8_sites": len(sites),
            "wired_v8_view_records": len(atoms),
            "wired_delta": len(wired) - len(sites),
            "wired_delta_explained": [f"{p}#{s}" for p, s in sorted(wired - sites)],
            "decl_source_vs_attrs": declarations(matrix["decl"], matrix["attrs"]),
            "lifecycle_same_name": [{"method": m, "total": sum(c.values()),
                                     "by_identity_status": {"proven": c["proven"], "unproven": c["unproven"]}}
                                    for m, c in sorted(matrix["lifecycle"].items())],
            "gap_ledger_vs_scan": {"v8_unsupported": len(gaps), "scan_nonwired_duel": len(scan),
                                   "delta": len(scan) - len(gaps),
                                   "delta_positions": [f"{p}#{s}" for p, s in sorted(scan - gap_sites)]},
            "creation_candidates": [dict(r, disposition="record_candidate" if (r["path"], r["ptr"]) in related
                                          else "open_identity_or_lifecycle_gap") for r in matrix["creation"]],
            "effect_source_relations": matrix["record_creation"]}
