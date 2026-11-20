"""Independently derive static library candidates from source calls and symbols."""
import json
from verify_completeness_source import scan, call_parts


def library_symbols(source):
    candidates = {}
    for path, kind, _, _, blob in source:
        if kind == "lib":
            for name in json.loads(blob).get("functions", {}):
                candidates.setdefault(name, set()).add(path)
    return {name: sorted(paths) for name, paths in sorted(candidates.items())}


def source_candidates(source, rows, library):
    path, _, _, _, blob = source
    by_pointer = {row["ptr"]: row for row in rows}
    dependencies = []
    for pointer, (kind, _, node) in scan(json.loads(blob)).items():
        if kind not in ("Call", "Invoke"):
            continue
        form, root, method = call_parts(node)
        row = by_pointer[pointer]
        # The row has already been reclassified from this source using frozen rules.
        if "O-DEP" not in row["obligations"]:
            continue
        name = method if form == "name" else None
        if form == "field" and root and method:
            name = ("Auxiliary" if root == "aux" else root) + "." + method
        if name not in library:
            continue
        instance = next(i for i in row["translation"] if i["obligation"] == "O-DEP")
        dependencies.append({"ptr": pointer, "symbol": name, "library_paths": library[name],
                             "status": "unproven", "obligation_id": instance["id"],
                             "gap_id": instance["gap_id"]})
    return dependencies
