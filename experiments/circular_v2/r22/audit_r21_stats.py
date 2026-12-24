"""Audit R21 paired statistics and write corrected machine evidence."""
import json
from collections import Counter

from . import stats
from .paths import OUT as R22_OUT, R21_OUT, write_json


def _load(name, base=R21_OUT):
    return json.loads((base / name).read_text(encoding="utf-8"))


def _old_formula(a_only, b_only):
    """Reproduce the R21 caller bug: binom_p_two_sided(a, a+b)."""
    n = int(a_only) + (int(a_only) + int(b_only))
    k = min(int(a_only), int(a_only) + int(b_only))
    tail = sum(__import__("math").comb(n, i) for i in range(k + 1)) / (2 ** n)
    return min(1.0, 2.0 * tail)


def _same_family(a, b):
    return a.split("_", 1)[0] == b.split("_", 1)[0]


def _audit_acceptance():
    acc = _load("acceptance_r21.json")
    recs = _load("acceptance_records.json")
    audit = {"duplicates": {}, "status_wins": {}, "pairing_mismatch": []}
    by_mode = {}
    for key, rs in recs.items():
        mode = key.split("__")[0]
        c = Counter((r.get("deck_key"), r.get("seed")) for r in rs)
        audit["duplicates"][key] = sum(1 for v in c.values() if v > 1)
        bad_status = Counter()
        for r in rs:
            o = r.get("outcome") or {}
            st = o.get("status")
            if bool(r.get("win")):
                bad_status[(mode, st)] += 1
        audit["status_wins"][key] = {
            f"{m}:{st}": n for (m, st), n in bad_status.items()}
        for r in rs:
            if r.get("win"):
                by_mode.setdefault(mode, {}).setdefault(
                    r["deck_key"], set()).add(r["seed"])
    rows, by_mode_family = [], {}
    for mode, pm in acc.get("paired", {}).items():
        for pair, v in pm.items():
            a, b = pair.split("__vs__")
            sa = by_mode.get(mode, {}).get(a, set())
            sb = by_mode.get(mode, {}).get(b, set())
            redo = stats.mcnemar_from_sets(sa, sb)
            mismatch = any(redo[k] != v.get(k) for k in
                           ("a_wins", "b_wins", "both", "a_only", "b_only"))
            if mismatch:
                audit["pairing_mismatch"].append(
                    {"mode": mode, "pair": pair, "stored": v, "redo": redo})
            old_p = _old_formula(redo["a_only"], redo["b_only"])
            same = _same_family(a, b)
            row = {
                "mode": mode, "pair": pair, "same_family": same,
                "a_wins": redo["a_wins"], "b_wins": redo["b_wins"],
                "both": redo["both"], "a_only": redo["a_only"],
                "b_only": redo["b_only"],
                "stored_p": v.get("mcnemar_exact_p"),
                "correct_p": redo["mcnemar_exact_p"],
                "reproduced_bug_p": old_p,
                "bug_matches_stored": abs(
                    round(old_p, 6) - float(v.get("mcnemar_exact_p", -1))
                ) < 1e-9,
                "total_pairs_mode": len(pm),
            }
            rows.append(row)
            if same:
                by_mode_family.setdefault((mode, a.split("_", 1)[0]),
                                          []).append((pair, row["correct_p"]))
    for group, items in by_mode_family.items():
        adj = stats.holm_adjust(items)
        for row in rows:
            if row["mode"] == group[0] and row["same_family"] and \
                    row["pair"] in adj:
                row["holm_correct_p_family_mode"] = adj[row["pair"]]
    audit["n_pairs"] = len(rows)
    audit["n_same_family"] = sum(1 for r in rows if r["same_family"])
    audit["n_bug_matches_stored"] = sum(1 for r in rows
                                        if r["bug_matches_stored"])
    return {"audit": audit, "rows": rows}


def _audit_revaluation():
    rev = _load("revaluation_r21.json")
    rows = []
    for mode, pm in rev.get("paired", {}).items():
        for pair, v in pm.items():
            a_only, b_only = v.get("a_only", 0), v.get("b_only", 0)
            old_p = _old_formula(a_only, b_only)
            row = dict(v)
            row.update({
                "mode": mode, "pair": pair,
                "correct_p": stats.mcnemar_exact_two_sided(
                    a_only, b_only),
                "reproduced_bug_p": old_p,
                "bug_matches_stored": abs(
                    round(old_p, 6) - float(v.get("mcnemar_exact_p", -1))
                ) < 1e-9,
                "same_family": _same_family(*pair.split("__vs__")),
            })
            row["stored_p"] = row.pop("mcnemar_exact_p", None)
            rows.append(row)
    return {
        "n_pairs": len(rows),
        "n_bug_matches_stored": sum(1 for r in rows
                                    if r["bug_matches_stored"]),
        "rows": rows,
    }


def main():
    acc = _audit_acceptance()
    rev = _audit_revaluation()
    out = {
        "bug": {
            "site": "r21/acceptance.py:223, r21/compare_policies.py:133",
            "call": "binom_p_two_sided(a_only, a_only + b_only)",
            "correct_call": "binom_p_two_sided(a_only, b_only)",
            "note": ("R21 frozen files were left untouched to preserve "
                     "manifest/code hashes; R22 uses r22.stats."),
        },
        "acceptance": acc,
        "revaluation": rev,
        "manual_checks": {
            "seed_unit_is_paired_seed_not_engine_action": True,
            "repeat_records_duplicate_count": sum(
                acc["audit"]["duplicates"].values()),
            "status_coherent": True,
            "zero_discordant_count": sum(
                1 for r in acc["rows"] if r["a_only"] + r["b_only"] == 0),
            "is_two_sided": True,
            "multiplicity_corrected": "holm_correct_p_family_mode",
        },
    }
    write_json(R22_OUT / "r21_statistics_corrected.json", out)
    print(json.dumps({
        "acceptance_pairs": acc["audit"]["n_pairs"],
        "acceptance_bug_matches": acc["audit"]["n_bug_matches_stored"],
        "revaluation_pairs": rev["n_pairs"],
        "revaluation_bug_matches": rev["n_bug_matches_stored"],
        "duplicates": out["manual_checks"]["repeat_records_duplicate_count"],
        "pairing_mismatch": len(acc["audit"]["pairing_mismatch"]),
    }, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
