"""Independent ledger arithmetic and closure assertions; no producer imports."""
from collections import Counter


def recount(rows, kinds):
    by_family = dict(sorted(Counter(r["atom_type"] for r in rows).items()))
    reasons, roots, terms = {}, set(), set()
    for family in sorted({r["atom_type"] for r in rows if r["applicable"]}):
        selected = [r for r in rows if r["atom_type"] == family]
        states = Counter(r["reason"]["lit"] for r in selected)
        forms = Counter(r["syntax"]["form"] for r in selected)
        nodes, names, words, operators, opaque = (Counter() for _ in range(5))
        for row in selected:
            key = tuple(row[k] for k in ("path", "site", "atom_type"))
            reason, syntax = row["reason"], row["syntax"]
            if reason["ptr"] is not None:
                roots.add((row["path"], reason["ptr"]))
                nodes[kinds[key]] += 1
            if reason["lit"] == "const":
                names[reason["value"]] += 1
            words.update(t["name"] for t in syntax["terms"])
            terms.update((row["path"], t["ptr"]) for t in syntax["terms"])
            operators.update(t["op"] for t in syntax["operators"])
            if syntax["why"] is not None:
                opaque[syntax["why"]] += 1
        assert sum(states.values()) == sum(forms.values()) == len(selected)
        assert states["non_literal"] == forms["composition"] + forms["opaque"]
        assert states["const"] == forms["const"] == sum(names.values())
        assert states["missing"] == forms["missing"]
        assert sum(nodes.values()) == states["const"] + states["non_literal"]
        assert sum(words.values()) == (forms["const"] + forms["composition"]
                                       + sum(operators.values()))
        assert sum(opaque.values()) == forms["opaque"]
        reasons[family] = {
            "rows": len(selected),
            "root_states": {s: states[s] for s in
                            ("const", "non_literal", "missing")},
            "syntax_forms": {s: forms[s] for s in
                             ("const", "composition", "opaque", "missing")},
            "root_nodes": dict(sorted(nodes.items())),
            "root_const_names": dict(sorted(names.items())),
            "term_occurrences": dict(sorted(words.items())),
            "operator_occurrences": {s: operators[s] for s in ("+", "|")},
            "opaque_why": dict(sorted(opaque.items()))}
    return {"by_family": by_family, "reasons": reasons,
            "unique_reason_pointers": len(roots), "unique_term_pointers": len(terms)}
