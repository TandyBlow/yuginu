"""Collect 30 source-review keys plus all v8/raw-scan exclusion witnesses."""
import argparse
import json
import pathlib
import sqlite3
import zipfile
from verify_completeness_source import jsonl, read


def resolve(document, ptr):
    value = document
    for token in ptr.split("/")[1:]:
        token = token.replace("~1", "/").replace("~0", "~")
        value = value[int(token)] if isinstance(value, list) else value[token]
    return value


def collect(out, db, lua_zip, report):
    with sqlite3.connect(f"file:{pathlib.Path(db).resolve().as_posix()}?mode=ro", uri=True) as conn:
        source = {p: (k, s, blob) for p, k, s, blob in conn.execute("SELECT path,kind,status,json FROM v2_script")}
    slots, alternatives = {}, []
    for row in jsonl(out / "node_ledger.jsonl"):
        p, ptr, cls = row["path"], row["ptr"], row["primary_class"]
        kind, status, _ = source[p]
        if len(alternatives) < 60:
            alternatives.append(row)
        key = "class:" + cls
        old = slots.get(key)
        if old is None or (kind == "lib" and source[old["path"]][0] != "lib") or (
                cls == "effect_record" and status == "partial" and source[old["path"]][1] != "partial"):
            slots[key] = row
        if kind == "lib":
            slots.setdefault("lib:" + p, row)
        if status == "partial":
            slots.setdefault("partial", row)
        for inst in row["translation"]:
            if inst["representation"]:
                for ref in inst["representation"]["key"]:
                    slots.setdefault("family:" + ref["atom_type"], row)
    def labels(row):
        p = row["path"]
        covered = {"class:" + row["primary_class"]}
        if source[p][0] == "lib":
            covered.add("lib:" + p)
        if source[p][1] == "partial":
            covered.add("partial")
        for inst in row["translation"]:
            if inst["representation"]:
                covered.update("family:" + r["atom_type"] for r in inst["representation"]["key"])
        return covered
    candidates = {(r["path"], r["ptr"]): r for r in list(slots.values()) + alternatives}
    chosen, pending = {}, set(slots)
    while pending:
        key = max(candidates, key=lambda k: len(labels(candidates[k]) & pending))
        row = candidates.pop(key)
        assert labels(row) & pending
        chosen[key] = row
        pending -= labels(row)
    for row in alternatives:
        if len(chosen) >= 30:
            break
        chosen.setdefault((row["path"], row["ptr"]), row)
    assert len(chosen) == 30, f"sample selection needs adjustment: {len(chosen)}"
    examples = []
    with zipfile.ZipFile(lua_zip) as archive:
        for (p, ptr), row in sorted(chosen.items()):
            doc = json.loads(source[p][2])
            span = row["span"]
            lines = archive.read(p).decode("utf-8-sig", errors="replace").splitlines()
            node = resolve(doc, ptr)
            examples.append({"path": p, "ptr": ptr, "node_kind": row["node_kind"],
                             "span": span, "lua": lines[span - 1] if span else None,
                             "primary_class": row["primary_class"], "roles": row["roles"],
                             "identity": row["identity"], "obligations": row["obligations"],
                             "source_node": node, "review_slots": sorted(labels(row))})
        matrix = read(out / "coverage_matrix.json")["reconciliation"]
        excluded = matrix["gap_ledger_vs_scan"]["delta_positions"] + matrix["wired_delta_explained"]
        witnesses = []
        for pos in excluded:
            p, ptr = pos.split("#", 1)
            doc = json.loads(source[p][2])
            ancestors = []
            parts = ptr.split("/")
            for end in range(2, len(parts)):
                ancestor = resolve(doc, "/".join(parts[:end]))
                if isinstance(ancestor, dict) and ancestor.get("node") in ("LocalFuncDef", "FuncLit"):
                    ancestors.append({"ptr": "/".join(parts[:end]), "node": ancestor["node"]})
            assert ancestors, pos
            witnesses.append({"position": pos, "source_node": resolve(doc, ptr),
                              "closure_ancestors": ancestors, "runtime_reachability": "unproven",
                              "exclusion": "v8 scanner stops at LocalFuncDef/FuncLit; raw lexical scan enters them"})
    result = {"samples": examples, "sample_count": len(examples), "coverage_slots": sorted(slots),
              "exclusion_witnesses": witnesses,
              "scope": "Source excerpts for review; automated evidence is not an independent human sign-off"}
    report.write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"sample_count": len(examples), "exclusion_witnesses": len(witnesses)}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=pathlib.Path, required=True)
    parser.add_argument("--db", required=True)
    parser.add_argument("--lua-zip", required=True)
    parser.add_argument("--report", type=pathlib.Path, required=True)
    args = parser.parse_args()
    collect(args.out, args.db, args.lua_zip, args.report)
