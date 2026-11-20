"""Collect successful cards only; no partially counted failed cards."""
import collections
import json
from .completeness_rules import SET_DECL


def collect(entries, matrix, backlog, stats):
    for row in entries:
        path, ptr, cls = row["path"], row["ptr"], row["primary_class"]
        kind, method = row["node_kind"], row["callee"]["method"]
        bucket = matrix["classes"].setdefault(cls, {"rows": 0, "calls": 0, "paths": set()})
        bucket["rows"] += 1
        bucket["paths"].add(path)
        if kind in ("Call", "Invoke"):
            stats["call_nodes"] += 1
            bucket["calls"] += 1
            key = json.dumps([row["callee"]["form"], row["callee"]["receiver_lexical"], method],
                             ensure_ascii=False)
            matrix["rules"][key] += 1
            if row["identity"]["object_type"] == "Duel":
                matrix["wired" if cls == "wired_action" else "nonwired"].append(
                    (path, ptr, method))
            if method in ("CreateEffect", "GlobalEffect", "Clone", "RegisterEffect"):
                matrix["lifecycle"][method][row["identity"]["status"]] += 1
                if method != "RegisterEffect":
                    matrix["creation"].append({"path": path, "ptr": ptr, "method": method,
                                               "identity": row["identity"]["status"]})
            if (method in SET_DECL | {"SetLabel", "SetLabelObject"} and row["callee"]["form"] == "field"
                    and row["callee"]["receiver_lexical"] != "Effect"):
                matrix["decl"].append((path, row["span"], ptr, method))
        elif kind == "EffectRecord":
            stats["effect_records"] += 1
            matrix["origins"][row["origin"]] += 1
            for attr in row["attrs"]:
                matrix["attrs"].append((path, attr["span"], attr["args_ptr"], attr["set"]))
            matrix["record_creation"].append({"path": path, "ptr": ptr,
                                               "origin": row["origin"],
                                               "source_candidates": row["source_candidates"]})
        elif kind == "SourceRef":
            stats["source_records"] += 1
        else:
            stats["noncall_nodes"] += 1
        for inst in row["translation"]:
            if inst["status"] not in ("gap", "unproven"):
                continue
            gap = backlog.setdefault(inst["gap_id"], {"sites": 0, "paths": set(), "ptrs": []})
            gap["sites"] += 1
            gap["paths"].add(path)
            if len(gap["ptrs"]) < 20:
                gap["ptrs"].append(f"{path}#{ptr}")
