"""Audit R9 normal_used handling and extra_min coverage omissions."""
from audit_r9_common import constraint_key, coverage_pct, extra_ok, summary_holds


def normal_used_audit(rows, goals, rb, entries, universal):
    full_rows = [r for r in rows if r.get("status") == "engine_verified"
                 and r.get("goal_name") == "full"]
    full_entries = [e for e in entries
                    if summary_holds(e["board"], goals["full"])]
    normal_sets = {}
    for e in full_entries:
        k = constraint_key(e["route"])
        normal_sets.setdefault(k, set()).add(
            bool((e["board"] or {}).get("normal_used")))
    return {
        "matrix_goal": goals["full"],
        "row_goal_has_normal_used": any(
            "normal_used" in (r.get("goal") or {}) for r in rows
            if r.get("goal_name") == "full"),
        "rows_verified": len(full_rows),
        "rows_normal_used_true": sum(
            1 for r in full_rows if (r.get("final_summary") or {}).get("normal_used")),
        "rows_normal_used_false": sum(
            1 for r in full_rows if not (r.get("final_summary") or {}).get("normal_used")),
        "rows_by_config": {
            "config_rows": {
                "verified": sum(1 for r in full_rows if r.get("natural_seed") is None),
                "normal_true": sum(1 for r in full_rows if r.get("natural_seed") is None
                                   and (r.get("final_summary") or {}).get("normal_used")),
            },
            "natural_rows": {
                "verified": sum(1 for r in full_rows if r.get("natural_seed") is not None),
                "normal_true": sum(1 for r in full_rows if r.get("natural_seed") is not None
                                   and (r.get("final_summary") or {}).get("normal_used")),
            },
        },
        "unique_full_constraints": {
            "total_including_nd": len(normal_sets),
            "normal_used_sets": {
                str(list(v)): sum(1 for x in normal_sets.values()
                                  if sorted(x) == list(v))
                for v in sorted({tuple(sorted(s)) for s in normal_sets.values()})
            },
            "baseline_rb_full_routes": len(rb["full"]),
            "baseline_rb_full_normal_true": sum(1 for r in rb["full"] if r.get("normal")),
        },
        "coverage_board_only_include_nd": {
            "program": universal["board_include_nd"]["program"]["full"],
            "original": universal["board_include_nd"]["original"]["full"],
        },
        "coverage_normal_required_include_nd": {
            "program": universal["normal_required"]["program"]["full"],
            "original": universal["normal_required"]["original"]["full"],
        },
        "coverage_normal_required_no_nd": {
            "program": universal["normal_required_no_nd"]["program"]["full"],
            "original": universal["normal_required_no_nd"]["original"]["full"],
        },
        "normal_required_route_counts": {
            "include_nd": universal["normal_required"]["route_counts"]["full"],
            "no_nd": universal["normal_required_no_nd"]["route_counts"]["full"],
        },
    }


def extra_min_audit(nd, decks, rb, baseline, universal, goal_names):
    prog_extra, orig_extra = decks["program_extra"], decks["original_extra"]
    orig = decks["original"]
    affected = {}
    for gname, rs in rb.items():
        bad = [r for r in rs if not extra_ok(r, orig_extra)]
        if bad:
            affected[gname] = {
                "total_routes": len(rs), "unsatisfied_original": len(bad),
                "extra_sets": sorted({str(sorted((r.get("extra_min") or {}).items()))
                                      for r in bad}),
            }
    after = {}
    for gname in sorted(affected):
        before = baseline["original"][gname]["percent"]
        filt = [r for r in rb[gname] if extra_ok(r, orig_extra)]
        after[gname] = {
            "before_percent": before,
            "after_percent": coverage_pct(filt, orig)["percent"],
            "overstatement_pp": round(before - coverage_pct(filt, orig)["percent"], 6),
        }
    return {
        "program_extra_count": sum(prog_extra.values()),
        "original_extra_count": sum(orig_extra.values()),
        "extra_diff_program_only": sorted(set(prog_extra) - set(orig_extra)),
        "extra_diff_original_only": sorted(set(orig_extra) - set(prog_extra)),
        "program_routes_missing_extra": sum(
            1 for rs in rb.values() for r in rs if not extra_ok(r, prog_extra)),
        "original_affected_baseline_goals": affected,
        "original_affected_coverage_before_after": after,
        "original_affected_universal_goals": {
            g: universal["board_orig_extra"]["original"][g]
            for g in goal_names if g in affected
        },
        "full_pair_hana_crystal_extra_min_sets": {
            g: sorted({str(sorted((r.get("extra_min") or {}).items()))
                       for r in rb[g]})
            for g in ("full", "pair", "hana", "crystal")},
        "new_dependency_extra_satisfied_both":
            extra_ok(nd["route"], orig_extra) and extra_ok(nd["route"], prog_extra),
    }
