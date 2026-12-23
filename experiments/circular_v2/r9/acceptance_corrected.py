"""Corrected R8 targeted acceptance: per-case starter, provenance, no overwrite."""
import json
import time
from pathlib import Path

from ..r8 import core
from ..r8.acceptance import load_cases, load_r7_replay
from ..r8.goalcheck import normalize_goal, snapshot_summary
from ..r8.semantics import SemanticSource
from . import patches, solver, specs
from .acceptance_targets import (_case, _elf_targets, _math_targets,
                                all_targets, check_summary)

OUT_SUB = "r8_acceptance_corrected"


def _run_target(target, source, facts, max_expansions=2500, time_limit=20.0):
    deck = target["deck"]
    raw = target["raw_condition"]
    spec = specs.strict_hand_spec(deck, [target["starter"]],
                                  seed=7, name=f"r9_accept_{target['name']}")
    t0 = time.perf_counter()
    row = solver.solve_goal(
        spec, target["condition"], source, facts,
        declared_hand=spec["hand"], max_expansions=max_expansions,
        time_limit=time_limit, probe_initial=True)
    row["name"] = target["name"]
    row["starter"] = target["starter"]
    row["deck"] = deck
    row["raw_condition"] = raw
    row["meta"] = target["meta"]
    summary = row.get("final_summary") or {}
    extra = target["meta"].get("condition_extended") or {}
    chk = check_summary(raw, extra, summary) if summary else None
    row["snapshot_check"] = chk
    if row["engine_verified"] and chk is not None and not chk["satisfied"]:
        row["status"] = "partial_condition"
        row["engine_goal_hit"] = True
        row["engine_verified"] = False
    else:
        row["engine_goal_hit"] = bool(row["engine_verified"])
    row["wall_seconds"] = round(time.perf_counter() - t0, 4)
    row.pop("witness_entries", None)
    row.pop("witness_trace", None)
    return row


def _compare_old(rows):
    old_path = core.R8_DIR / "r8_acceptance_results" / "targeted.json"
    if not old_path.exists():
        return {"available": False}
    old = json.loads(old_path.read_text(encoding="utf-8"))
    old_by = {r["name"]: r for r in old.get("rows", ())}
    out = []
    for r in rows:
        o = old_by.get(r["name"])
        if o is None:
            out.append({"name": r["name"], "old": None,
                        "new_status": r["status"], "verdict": "new_row"})
            continue
        old_starter = 36521307 if r["name"].startswith("math") else 13597785
        mismatch = int(r["starter"]) != int(old_starter)
        new_norm = "full" if r["status"] == "engine_verified" else r["status"]
        same_result = (o.get("status") == new_norm)
        missing = (r.get("snapshot_check") or {}).get("missing") or []
        if mismatch:
            verdict = "old_invalid_wrong_starter"
        elif any(m[0] == "grave_contains" for m in missing):
            verdict = "old_incomplete_condition"
        elif same_result:
            verdict = "consistent_valid"
        else:
            verdict = "changed_after_rerun"
        out.append({"name": r["name"], "old_status": o.get("status"),
                    "new_status": new_norm, "old_starter_used":
                    old_starter, "declared_starter": r["starter"],
                    "old_condition": o.get("condition"),
                    "new_condition": r["raw_condition"],
                    "old_verdict": verdict})
    counts = {}
    for x in out:
        counts[x["old_verdict"]] = counts.get(x["old_verdict"], 0) + 1
    return {"available": True, "old_status_counts": old.get("status_counts"),
            "verdict_counts": counts, "rows": out}


def run_corrected(out_sub=OUT_SUB, max_expansions=2500, time_limit=20.0):
    patches.apply()
    cases = load_cases()
    r7 = load_r7_replay()
    targets = all_targets(cases)
    src = SemanticSource("raw_lua_only")
    rows = []
    by_key = {}
    t0 = time.perf_counter()
    for target in targets:
        key = (target["deck"], target["starter"])
        if key not in by_key:
            spec = specs.strict_hand_spec(target["deck"], [target["starter"]],
                                          seed=7)
            by_key[key] = (spec, src.load_all(core.semantic_scope(spec)))
        _spec, facts = by_key[key]
        rows.append(_run_target(target, src, facts, max_expansions, time_limit))
    counts = {}
    for r in rows:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    out = {
        "schema": "r9_r8_acceptance_corrected_v1",
        "source_manifest": "r8 freeze manifest untouched; r9 wrapper applied",
        "r7_replay_expected": r7.get("expected"),
        "cases_version": cases.get("version"),
        "status_counts": counts,
        "comparison_to_r8": _compare_old(rows),
        "rows": rows,
        "elapsed_sec": round(time.perf_counter() - t0, 4),
    }
    path = core.R8_DIR.parent / "r9_results" / out_sub / "targeted.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    core.write_json(path, out)
    src.close()
    return path


def main():
    print(json.dumps({"corrected_acceptance": str(run_corrected())}))


if __name__ == "__main__":
    main()
