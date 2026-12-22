"""Independent post-search acceptance matcher. Reads cases.json only here."""
from pathlib import Path

from .acceptance_match import _item, _run_keys, _term_codes
from .core import R6_ACCEPTANCE, ensure_results, read_json, write_json
from .search_a import verify_frozen


def evaluate_acceptance(root=None, results_dir=None, fulfillment=None):
    results_dir = Path(results_dir or ensure_results())
    index = verify_frozen(results_dir)
    if not index.get("hash_ok"):
        raise RuntimeError(f"A artifacts changed: {index.get('hash_bad')}")
    cases = read_json(R6_ACCEPTANCE / "cases.json")
    runs_data = {}
    for rec in index["runs"]:
        runs_data[rec["key"]] = read_json(results_dir / rec["path"])
    if fulfillment is None and (results_dir / "fulfillment.json").exists():
        fulfillment = read_json(results_dir / "fulfillment.json")
    evidence = (fulfillment or {}).get("acceptance_dimensions") or {}
    math_cand_runs = _run_keys(runs_data, group="math", deck="原神_candidate.ydk")
    math_all_runs = _run_keys(runs_data, group="math")
    elf_cand_runs = _run_keys(runs_data, deck="耀圣_candidate.ydk")
    elf_all_runs = _run_keys(runs_data, deck="耀圣_candidate.ydk")
    out = {"schema": "r6_acceptance_v1",
           "acceptance_loaded_after_freeze": True,
           "search_index_sha256": index.get("index", {}).get("sha256"),
           "search_hash_ok": index.get("hash_ok"),
           "cases_sha256": __import__("hashlib").sha256(
               (R6_ACCEPTANCE / "cases.json").read_bytes()).hexdigest(),
           "mathmech": [], "elfnote": [], "starter_runs": {},
           "code_presence": {}, "unconfirmed": cases.get("unconfirmed", [])}

    m = cases["mathmech"]
    items = [
        ("math.field", [{"field": m["field"]}], math_all_runs),
        ("math.set_trap", [{"szone": m["set"]}], math_all_runs),
        ("math.spell_trap_negate_via_grave",
         [{"field": [64211118], "grave": [m["spell_trap_negate_via"]]}],
         math_all_runs),
        ("math.opponent_xyz",
         [{"field": [m["opponent_turn"]["xyz"]]}], math_all_runs),
        ("math.opponent_material_graveyard_or_overlay",
         [{"field": [m["opponent_turn"]["xyz"]],
           "grave": [m["opponent_turn"]["material"]]},
          {"field": [m["opponent_turn"]["xyz"]],
           "overlay": [m["opponent_turn"]["material"]]}], math_all_runs),
    ]
    for opt in m.get("optional", ()):
        if "grave" in opt and "link" in opt:
            items.append((f"math.optional_grave_{opt['grave']}_link_{opt['link']}",
                          [{"grave": [opt["grave"]],
                            "field": [opt["link"]]}],
                          math_all_runs))
        elif "field" in opt:
            items.append((f"math.optional_field_{opt['field']}",
                          [{"field": [opt["field"]]}], math_all_runs))
    for label, reqs, keys in items:
        out["mathmech"].append(_item(label, reqs, runs_data, keys,
                                     evidence.get(label)))

    e = cases["elfnote"]
    base = {"field": e["base"]["field"], "szone": e["base"]["backrow"]}
    out["elfnote"].append(_item("elf.base", [base], runs_data, elf_cand_runs,
                                evidence.get("elf.base")))
    for gi, group in enumerate(e["groups"]):
        for starter in group["starters"]:
            key = f"elf_cand_single_{starter}"
            own = [key] if key in runs_data else []
            for variant in group["variants"]:
                req = dict(base)
                req = {k: list(v) for k, v in req.items()}
                if variant.get("field_candidate"):
                    req["field"] = list(req["field"]) + list(variant["field_candidate"])
                if variant.get("field"):
                    req["field"] = list(req["field"]) + list(variant["field"])
                if variant.get("hand"):
                    req["hand"] = list(variant["hand"])
                label = (f"elf.g{gi}.starter_{starter}.{variant.get('policy', 'variant')}")
                out["elfnote"].append(_item(label, [req], runs_data, own,
                                            evidence.get(label)))
                anyreq = {k: list(v) for k, v in req.items()}
                out["elfnote"].append(_item(
                    label + ".all_elf_runs", [anyreq], runs_data, elf_cand_runs,
                    evidence.get(label)))
    for code in e.get("opponent_turn_test_each", ()):
        reqs = [{z: [code]} for z in ("hand", "field", "grave")]
        it = _item(f"elf.opponent_turn_code_{code}", reqs, runs_data,
                   elf_cand_runs, evidence.get(f"elf.opponent_turn_code_{code}"))
        out["elfnote"].append(it)

    for run_key in sorted(runs_data):
        run = runs_data[run_key]
        seen = {}
        for t in run.get("terminals", ()):
            for c in _term_codes(t)["any"] | _term_codes(t)["activated"]:
                seen[c] = seen.get(c, 0) + 1
        out["code_presence"][run_key] = seen
    out["summary"] = {
        "math_found": sum(1 for x in out["mathmech"] if x["found_any"]),
        "math_total": len(out["mathmech"]),
        "elf_found": sum(1 for x in out["elfnote"] if x["found_any"]),
        "elf_total": len(out["elfnote"]),
    }
    out["written"] = write_json(results_dir / "acceptance.json", out)
    return out


if __name__ == "__main__":
    import json
    r = evaluate_acceptance()
    print(json.dumps({"summary": r["summary"], "written": r["written"]},
                     ensure_ascii=False, indent=1))
    for x in r["mathmech"]:
        print("MATH", x["item"], x["found_any"],
              {k: v["matched_count"] for k, v in x["runs"].items() if v["matched_count"]})
    for x in r["elfnote"]:
        if x["found_any"]:
            print("ELF", x["item"], {k: v["matched_count"] for k, v in x["runs"].items() if v["matched_count"]})
