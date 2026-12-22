"""Offline A vs B classification for R6 acceptance targets."""
from collections import Counter

from .core import ensure_results, read_json, write_json

B_MAP = {
    "math.field": ["math_field_core", "math_full_board",
                   "math_field_pair64865"],
    "math.spell_trap_negate_via_grave": ["math_dump_negate_dragon"],
    "math.opponent_xyz": ["math_laplacian_material"],
    "math.opponent_material_graveyard_or_overlay": ["math_laplacian_material"],
    "math.optional_grave_74652966_link_13203964":
        ["math_grave_74652966_link_13203964"],
    "elf.base": ["elf_base_nat_3"],
}


def _b_for(label):
    if label in B_MAP:
        return B_MAP[label]
    if "starter_13597785.unprotected" in label:
        return ["elf_g1_unprotected_13597785"]
    if "starter_13597785.play_around" in label:
        return ["elf_g1_playaround_13597785"]
    if "starter_59581480" in label:
        return ["elf_g1_base_59581480"]
    if "starter_64491754" in label:
        return ["elf_g1_base_64491754"]
    if "starter_97556336" in label:
        return ["elf_g2_97556336"]
    if "starter_25661743" in label:
        return ["elf_g2_25661743"]
    return []


def _budget_of(stats):
    b = (stats or {}).get("budget") or []
    return list(b)


def _a_stats(accept, results_dir, index):
    out = {}
    for rec in index.get("runs", ()):
        d = read_json(results_dir / rec["path"])
        out[rec["key"]] = d.get("stats") or {}
    return out


def _reason(label, a_found, b_found, a_stats, b_stats, b_keys, a_index):
    if a_found and b_found:
        return "A_found_and_B_found"
    if a_found:
        return "A_found_B_not_required_or_not_found"
    if b_found:
        return "A_missed_B_found"
    if label.startswith("elf.g") and "starter_56651978" in label:
        key = "elf_cand_single_56651978"
        st = a_stats.get(key) or {}
        if not st.get("budget") and not st.get("blocked_states"):
            return "single_card_no_legal_action_needs_another_elfnote_card"
    for k in b_keys:
        if b_stats.get(k, {}).get("budget"):
            return "budget_insufficient_not_proven_unreachable"
    for k, st in a_stats.items():
        if st.get("budget") and label.startswith(("math.", "elf.")):
            if any(k.startswith("math") if label.startswith("math") else
                   k.startswith("elf") for _ in [0]):
                return "budget_insufficient_not_proven_unreachable"
    return "not_found_in_tested_space"


def run_compare_ab(results_dir=None):
    results_dir = ensure_results() if results_dir is None else results_dir
    acc = read_json(results_dir / "acceptance.json")
    bi = read_json(results_dir / "search_b_index.json")
    ai = read_json(results_dir / "search_a_index.json")
    b_stats = {r["key"]: read_json(results_dir / r["path"]).get("stats", {})
               for r in bi.get("runs", ())}
    b_found_map = {r["key"]: r["found"] for r in bi.get("runs", ())}
    a_stats = _a_stats(acc, results_dir, ai)
    rows = []
    for item in acc.get("mathmech", []) + acc.get("elfnote", []):
        label = item["item"]
        if not (label.startswith("math.") or label.startswith("elf.")):
            continue
        a_found = bool(item.get("found_any"))
        keys = _b_for(label)
        b_found = any(b_found_map.get(k) for k in keys)
        rows.append({
            "target": label, "A_found": a_found, "B_found": b_found,
            "B_runs": keys,
            "classification": _reason(label, a_found, b_found, a_stats,
                                      b_stats, keys, ai),
            "B_evidence": [{"run": k, "found": b_found_map.get(k),
                            "budget": _budget_of(b_stats.get(k))}
                           for k in keys],
        })
    counts = Counter(r["classification"] for r in rows)
    out = {
        "schema": "r6_compare_ab_v1",
        "acceptance_loaded_offline": True,
        "rows": rows,
        "summary": {
            "rows": len(rows),
            "A_found_rows": sum(1 for r in rows if r["A_found"]),
            "B_found_rows": sum(1 for r in rows if r["B_found"]),
            "both_found": sum(1 for r in rows if r["A_found"] and r["B_found"]),
            "A_missed_B_found": sum(1 for r in rows
                                    if not r["A_found"] and r["B_found"]),
            "classes": dict(counts),
        },
        "B_runs": [{"key": r["key"], "found": r["found"],
                    "matched_count": r["matched_count"],
                    "nodes": r["nodes"], "elapsed_sec": r["elapsed_sec"],
                    "budget": r["budget"]} for r in bi.get("runs", ())],
    }
    out["written"] = write_json(results_dir / "compare_ab.json", out)
    return out


if __name__ == "__main__":
    import json
    r = run_compare_ab()
    print(json.dumps(r["summary"], ensure_ascii=False, indent=1))
    for row in r["rows"]:
        if row["B_found"] or row["target"].startswith("math.field"):
            print(row["target"], row["A_found"], row["B_found"],
                  row["classification"])
