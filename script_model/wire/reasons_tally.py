"""Committed-record REASON accounting; no AST evaluation or phase inference."""
from collections import Counter

STATES = ("const", "non_literal", "missing")
FORMS = ("const", "composition", "opaque", "missing")


def tally(rows, kinds):
    families, reasons = Counter(), {}
    reason_ptrs, term_ptrs = set(), set()
    for row, kind in zip(rows, kinds):
        atom = row["atom_type"]
        families[atom] += 1
        if not row["applicable"]:
            continue
        bucket = reasons.setdefault(atom, {
            "rows": 0, "root_states": Counter({s: 0 for s in STATES}),
            "syntax_forms": Counter({s: 0 for s in FORMS}),
            "root_nodes": Counter(), "root_const_names": Counter(),
            "term_occurrences": Counter(),
            "operator_occurrences": Counter({"+": 0, "|": 0}),
            "opaque_why": Counter()})
        reason, syntax = row["reason"], row["syntax"]
        bucket["rows"] += 1
        bucket["root_states"][reason["lit"]] += 1
        bucket["syntax_forms"][syntax["form"]] += 1
        if reason["ptr"] is not None:
            reason_ptrs.add((row["path"], reason["ptr"]))
            bucket["root_nodes"][kind] += 1
        if reason["lit"] == "const":
            bucket["root_const_names"][reason["value"]] += 1
        for term in syntax["terms"]:
            bucket["term_occurrences"][term["name"]] += 1
            term_ptrs.add((row["path"], term["ptr"]))
        bucket["operator_occurrences"].update(o["op"]
                                                for o in syntax["operators"])
        if syntax["why"] is not None:
            bucket["opaque_why"][syntax["why"]] += 1
    reasons = {fam: {k: (dict(sorted(v.items())) if isinstance(v, Counter)
                         else v) for k, v in bucket.items()}
               for fam, bucket in sorted(reasons.items())}
    return {"by_family": dict(sorted(families.items())), "reasons": reasons,
            "unique_reason_pointers": len(reason_ptrs),
            "unique_term_pointers": len(term_ptrs)}
