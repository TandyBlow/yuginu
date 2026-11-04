"""Independent folds from verified ledger rows; no producer imports."""
import collections
import json
from verify_completeness_source import ordered_equal as equal
from verify_completeness_rows import GAP, REASON
from verify_completeness_dependencies import source_candidates

KINDS = {"G-action": "action_family", "G-structure": "field", "G-decl": "declaration",
         "G-trigger": "declaration", "G-condition": "declaration", "G-cost": "declaration",
         "G-target": "declaration", "G-oper": "declaration", "G-limit": "declaration",
         "G-duration": "declaration", "G-reg": "field", "G-dep": "dependency",
         "G-helper": "helper", "G-dynamic": "dynamic", "G-identity": "identity_unproven",
         "G-review": "needs_review", "G-fidelity": "field"}


def start():
    return {"classes": {}, "rules": collections.Counter(), "totals": collections.Counter(),
            "origins": collections.Counter(), "gaps": {}, "wired": [], "nonwired": [],
            "declarations": [], "attrs": [], "lifecycle": {}, "creation": [], "records": []}


def consume(rows, state):
    from rules_sets import SET_DECL
    for row in rows:
        p, ptr, cls, k = row["path"], row["ptr"], row["primary_class"], row["node_kind"]
        method = row["callee"]["method"]
        counts = state["classes"].setdefault(cls, {"rows": 0, "calls": 0, "paths": set()})
        counts["rows"] += 1
        counts["paths"].add(p)
        if k in ("Call", "Invoke"):
            counts["calls"] += 1
            state["totals"]["call_nodes"] += 1
            rule = json.dumps([row["callee"]["form"], row["callee"]["receiver_lexical"], method], ensure_ascii=False)
            state["rules"][rule] += 1
            if row["identity"]["object_type"] == "Duel":
                state["wired" if cls == "wired_action" else "nonwired"].append((p, ptr, method))
            if method in ("CreateEffect", "GlobalEffect", "Clone", "RegisterEffect"):
                state["lifecycle"].setdefault(method, collections.Counter())[row["identity"]["status"]] += 1
                if method != "RegisterEffect":
                    state["creation"].append({"path": p, "ptr": ptr, "method": method,
                                              "identity": row["identity"]["status"]})
            if method in SET_DECL | {"SetLabel", "SetLabelObject"} and row["callee"]["form"] == "field" and row["callee"]["receiver_lexical"] != "Effect":
                state["declarations"].append((p, row["span"], ptr, method))
        elif k == "EffectRecord":
            state["totals"]["effect_records"] += 1
            state["origins"][row["origin"]] += 1
            state["attrs"].extend((p, a["span"], a["args_ptr"], a["set"]) for a in row["attrs"])
            state["records"].append({"path": p, "ptr": ptr, "origin": row["origin"],
                                     "source_candidates": row["source_candidates"]})
        elif k != "SourceRef":
            state["totals"]["noncall_nodes"] += 1
        for instance in row["translation"]:
            if instance["status"] not in ("gap", "unproven"):
                continue
            gap = state["gaps"].setdefault(instance["gap_id"], {"count": 0, "paths": set(), "ptrs": []})
            gap["count"] += 1
            gap["paths"].add(p)
            if len(gap["ptrs"]) < 20:
                gap["ptrs"].append(f"{p}#{ptr}")


def check_card(actual, rows, source, library):
    path, kind, status, _, _ = source
    gaps = [{"gap_id": inst["gap_id"], "obligation": inst["obligation"], "ptr": r["ptr"], "reason": REASON}
            for r in rows for inst in r["translation"] if inst["status"] in ("gap", "unproven")]
    dependencies = source_candidates(source, rows, library)
    expected = {"path": path, "source_kind": kind, "accounting_status": "complete",
                "translation_status": "gap_listed" if gaps else "closed",
                "obligations_total": sum(len(r["translation"]) for r in rows),
                "obligations_open": len(gaps),
                "class_counts": dict(collections.Counter(r["primary_class"] for r in rows)),
                "converter_status": status, "gaps": gaps,
                "lib_deps": sorted({p for c in dependencies for p in c["library_paths"]})}
    equal(actual, expected, f"per_card fold {path}")
    return dependencies


def check_backlog(actual, state):
    expected = []
    for gid, counts in state["gaps"].items():
        expected.append({"id": gid, "kind": KINDS[gid], "title": gid,
                         "obligation": next((o for o, g in GAP.items() if g == gid), "O-DEP"),
                         "call_sites": counts["count"], "cards": len(counts["paths"]),
                         "source_ptrs": counts["ptrs"], "positions_more": counts["count"] - len(counts["ptrs"]),
                         "proposal": "Translate and prove the obligation before closing it",
                         "priority_basis": f"call_sites={counts['count']}, cards={len(counts['paths'])}"})
    expected.sort(key=lambda r: (r["kind"], r["id"]))
    equal(actual, {"schema": "completeness-backlog-v1", "items": expected,
                   "totals": {"items": len(expected), "call_sites": sum(v["count"] for v in state["gaps"].values()),
                              "distinct_cards": len(set().union(*(v["paths"] for v in state["gaps"].values())))}}, "backlog fold")


def check_matrix(actual, state, sources, catalog, reconciliation):
    classes = {c: {"rows": state["classes"].get(c, {}).get("rows", 0),
                   "calls": state["classes"].get(c, {}).get("calls", 0),
                   "cards": len(state["classes"].get(c, {}).get("paths", []))}
               for c in sorted(catalog["rule_to_obligations"])}
    totals = {key: state["totals"][key] for key in ("call_nodes", "noncall_nodes", "effect_records")}
    totals.update(effect_records_create=state["origins"]["create"], effect_records_clone=state["origins"]["clone"],
                  scripts=len(sources), cards=sum(r[1] == "card" for r in sources), libs=sum(r[1] == "lib" for r in sources))
    equal(actual, {"schema": "completeness-matrix-v1", "totals": totals, "by_class": classes,
                   "by_rule": {k: {"calls": v} for k, v in sorted(state["rules"].items())},
                   "reconciliation": reconciliation, "residue": {"count": 0, "assertion": "count==0"}}, "coverage matrix fold")
