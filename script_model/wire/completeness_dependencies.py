"""Library symbol candidates are dependency evidence, never binding proofs."""


def library_candidates(entries, library):
    result = []
    for row in entries:
        if row["node_kind"] not in ("Call", "Invoke") or "O-DEP" not in row["obligations"]:
            continue
        call = row["callee"]
        symbol = None
        if call["form"] == "name":
            symbol = call["method"]
        elif call["form"] == "field" and call["receiver_lexical"] and call["method"]:
            root = "Auxiliary" if call["receiver_lexical"] == "aux" else call["receiver_lexical"]
            symbol = root + "." + call["method"]
        paths = library.get(symbol, [])
        if not paths:
            continue
        obligation = next(t for t in row["translation"] if t["obligation"] == "O-DEP")
        result.append({"ptr": row["ptr"], "symbol": symbol, "library_paths": sorted(paths),
                       "status": "unproven", "obligation_id": obligation["id"],
                       "gap_id": obligation["gap_id"]})
    return result
