"""Independently reconcile occurrences and count lifecycle units separately."""
import collections
import json
from verify_completeness_source import HERE, jsonl


def reconcile(state, paths):
    atom_keys = []
    for row in jsonl(HERE / "export_v8/atoms.jsonl"):
        if row["path"] in paths:
            atom_keys.append((row["path"], row["site"], row["atom_type"]))
    gap_keys = []
    for row in jsonl(HERE / "export_v8/gaps.jsonl"):
        if row["path"] in paths and row["gap_kind"] == "unsupported_call":
            gap_keys.append((row["path"], row["site"]))
    wired = {(p, ptr) for p, ptr, _ in state["wired"]}
    represented = {(p, ptr) for p, ptr, _ in atom_keys}
    nonwired = {(p, ptr) for p, ptr, _ in state["nonwired"]}
    known = set(gap_keys)
    decls = []
    for method in sorted({r[3] for r in state["declarations"] + state["attrs"]}):
        counts = collections.Counter((p, s) for p, s, _, m in state["attrs"] if m == method)
        consumed, extras = 0, []
        for p, s, ptr, m in state["declarations"]:
            if m != method:
                continue
            if counts[(p, s)]:
                counts[(p, s)] -= 1
                consumed += 1
            else:
                extras.append(f"{p}#{ptr}")
        decls.append({"set": method, "source": sum(r[3] == method for r in state["declarations"]),
                      "attrs": sum(r[3] == method for r in state["attrs"]), "matched": consumed,
                      "unmatched_source": len(extras), "unmatched_attrs": sum(counts.values()),
                      "unmatched_source_positions": extras[:40], "positions_more": max(0, len(extras) - 40)})
    related = {(r["path"], ptr) for r in state["records"] for ptr in r["source_candidates"]}
    return {"wired_tree_calls": len(wired), "wired_v8_sites": len(represented),
            "wired_v8_view_records": len(atom_keys),
            "wired_delta": len(wired) - len(represented),
            "wired_delta_explained": [f"{p}#{ptr}" for p, ptr in sorted(wired - represented)],
            "decl_source_vs_attrs": decls,
            "lifecycle_same_name": [{"method": m, "total": sum(c.values()),
                                     "by_identity_status": {"proven": c["proven"], "unproven": c["unproven"]}}
                                    for m, c in sorted(state["lifecycle"].items())],
            "gap_ledger_vs_scan": {"v8_unsupported": len(gap_keys), "scan_nonwired_duel": len(nonwired),
                                   "delta": len(nonwired) - len(gap_keys),
                                   "delta_positions": [f"{p}#{ptr}" for p, ptr in sorted(nonwired - known)]},
            "creation_candidates": [dict(r, disposition="record_candidate" if (r["path"], r["ptr"]) in related
                                          else "open_identity_or_lifecycle_gap") for r in state["creation"]],
            "effect_source_relations": state["records"]}
