"""Completeness audit: conservative obligations and source accounting."""
import collections
from .completeness_aggregate import instances_for
from .completeness_classify import classify_call
from .completeness_rules import SET_ROLE
from .capabilities import METHOD_FAMILIES

EVIDENCE = {"Duel": "proven_duel", "Effect": "proven_effect", "aux": "proven_aux"}


def _base(path, sha, ptr, kind, span, primary, obligations, roles):
    return {"path": path, "ptr": ptr, "node_kind": kind,
            "source_sha256": sha, "span": span, "lua_line": None,
            "callee": {"form": "noncall", "receiver_lexical": None, "method": None},
            "identity": {"status": "not_applicable", "object_type": None, "candidates": []},
            "evidence_req": "source_correspondence", "primary_class": primary,
            "roles": roles, "obligations": obligations, "arg_evidence": {},
            "function": None, "rule_id": primary}


def card_rows(path, sha, doc, scanned, references):
    calls, noncalls, effects = scanned
    result = []
    for call in calls:
        classification = classify_call(call["node"], call["root"],
                                       EVIDENCE.get(call["root"], "unproven"))
        row = _base(path, sha, call["ptr"], call["node_kind"], call["span"],
                    classification["primary_class"], classification["obligations"],
                    classification["roles"])
        row.update(classification)
        row["callee"] = {"form": call["form"], "receiver_lexical": call["root"],
                         "method": call["method"]}
        row["function"] = function_of(call["ptr"])
        refs = references.get((path, call["ptr"]), [])
        families = sorted(METHOD_FAMILIES.get(call["method"], ()))
        refs = [r for r in refs if r["function"] == row["function"]
                and r["script_sha256"] == sha and r["atom_type"] in families]
        if len(refs) != len(references.get((path, call["ptr"]), [])):
            refs = []
        row["translation"] = instances_for(row, refs)
        result.append(row)
    for entry in noncalls:
        row = _base(path, sha, entry["ptr"], entry["node_kind"], entry["span"],
                    "noncall_structure", ["O-REPR-STRUCT"], ["structure"])
        row["function"] = function_of(entry["ptr"])
        row["translation"] = instances_for(row)
        result.append(row)
    for entry in effects:
        rec, ptr = entry["record"], entry["ptr"]
        row = _base(path, sha, ptr, "EffectRecord", entry["span"], "effect_record",
                    ["O-REG"], ["lifecycle"])
        candidates = [c["ptr"] for c in calls if c["span"] == entry["span"]
                      and c["node"] == rec.get("creation")]
        row.update(origin=rec.get("origin"), clone_of=rec.get("clone_of"),
                   creation_ptr=ptr + "/creation", source_candidates=candidates,
                   register_ptrs=[f"{ptr}/register/{i}" for i in range(len(rec.get("register", [])))],
                   attrs=[{"set": a.get("set"), "span": a.get("span"),
                           "role": SET_ROLE.get(a.get("set"), "unclassified"),
                           "args_ptr": f"{ptr}/attrs/{i}/args"}
                          for i, a in enumerate(rec.get("attrs", []))],
                   handlers=rec.get("handlers", {}), view=rec.get("view"),
                   unexplained=rec.get("unexplained"))
        row["translation"] = instances_for(row)
        result.append(row)
    row = _base(path, sha, "/source", "SourceRef", None, "lua_to_v2_fidelity",
                ["O-FIDELITY"], ["source_fidelity"])
    row["translation"] = instances_for(row)
    result.append(row)
    return sorted(result, key=lambda r: (r["ptr"], r["node_kind"]))


def function_of(ptr):
    if ptr.startswith("/functions/"):
        return ptr.split("/")[2].replace("~1", "/").replace("~0", "~")
    return None


def fold_card(path, kind, status, entries):
    gaps = [{"gap_id": t["gap_id"], "obligation": t["obligation"],
             "ptr": r["ptr"], "reason": "尚无满足该义务的表示及闭合证据"}
            for r in entries for t in r["translation"] if t["status"] in ("gap", "unproven")]
    return {"path": path, "source_kind": kind, "accounting_status": "complete",
            "translation_status": "gap_listed" if gaps else "closed",
            "obligations_total": sum(len(r["translation"]) for r in entries),
            "obligations_open": len(gaps),
            "class_counts": dict(collections.Counter(r["primary_class"] for r in entries)),
            "converter_status": status, "gaps": gaps, "lib_deps": []}
