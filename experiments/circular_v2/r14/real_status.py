"""Explicit status classification for R14 real-deck evidence."""


def status_classification(res):
    """Explicitly separate result classes for the R14 real-deck section."""
    z = res["zhanji"]
    y = res["yaosheng"]
    w = res["witch"]
    saved = res["saved_engine_evidence"]
    r11 = saved.get("r11_deck_eval", {}).get("variants", {})
    r13_rows = {r.get("card"): r for r in saved.get("r13_generality_rows", [])}
    yao_engine = {}
    for name in ("original", "program_r9", "expanded_full",
                 "r11_candidate", "r11_alt975"):
        v = r11.get(name)
        if v:
            yao_engine[name] = {
                "engine_verified": v.get("verified"), "n": v.get("n"),
                "outcomes": v.get("outcomes")}
        else:
            yao_engine[name] = "saved R11 deck_eval has no matching variant; "
    r13_summary = {}
    for cid in (36521307, 87804365):
        row = r13_rows.get(cid)
        if not row:
            continue
        stats = row.get("stats") or {}
        r13_summary[str(cid)] = {
            "plans_found": row.get("plans_found"),
            "exhausted": stats.get("exhausted"),
            "elapsed_sec": stats.get("elapsed_sec"),
            "status": ("budget_exhausted_with_plans"
                       if stats.get("exhausted") and row.get("plans_found")
                       else "budget_exhausted"
                       if stats.get("exhausted")
                       else "search_complete_no_plan"
                       if not row.get("plans_found")
                       else "plans_found_no_engine_verified_here"),
        }
    return {
        "zhanji": {
            "abstract_route_db": {
                "routes_total": z["route_count_total"],
                "routes_extra_available": z["route_count_after_extra_filter"],
                "F5": z["F_curve_route_db"][4]["probability"],
                "K": z["K"]},
            "engine_verified": {
                "saved_r9_known_r8_outcomes": saved.get(
                    "r9_generality", {}).get("known_r8_outcomes"),
                "note": "R9 saved outcomes; R13 row 36521307 plans_found=3 "
                        "but L1 precondition_step_not_executed per R13 report."},
            "search_not_found": {
                "r13_rows": {k: v for k, v in r13_summary.items()
                             if v["status"].startswith("search_complete")},
                "scope": "frozen R13 config only; not a full-pool proof"},
            "budget_exhausted": {
                "r13_rows": {k: v for k, v in r13_summary.items()
                             if v["status"].startswith("budget_exhausted")}},
            "proven_unreachable": {
                "unavailable_routes_in_this_deck": z["proven_unavailable_routes"],
                "starter_absent_copy_sweep": [r for r in z["starter_copy_sweep"]
                                              if r["copies"] == 0]},
        },
        "yaosheng": {
            "abstract_route_db": {
                name: {g: {"F5": rec["goals"][g]["F_curve_h1_to_5"][4]["probability"],
                           "R_H5": next(x["R_H"] for x in rec["goals"][g]["waiting_mc"]["H_sensitivity"] if x["H"] == 5),
                           "P_T_inf_mc": rec["goals"][g]["waiting_mc"]["never_within_all_draws"]}
                       for g in ("any", "full")}
                for name, rec in y["decks"].items()},
            "engine_verified": yao_engine,
            "search_not_found": {
                "outcomes_abstract_only": {
                    k: (v.get("outcomes") or {}).get("abstract_only", 0)
                    for k, v in r11.items()},
                "note": "engine unverified/solver abstract_only or model_not_found "
                        "in saved R11 matrix; not full-pool impossible proof"},
            "budget_exhausted": {
                k: (v.get("outcomes") or {}).get("budget_exhausted", 0)
                for k, v in r11.items()},
            "proven_unreachable": {
                "note": "no deck-level proven unreachable; full goal "
                        "static_possible_full_hand=False means deck_min cards "
                        "cannot remain when hand=whole deck, not that no hand works."},
        },
        "witch": {
            "abstract_route_db": {
                name: {"F5": rec["math"]["F_curve"][5]["probability"],
                       "K": rec["math"].get("K"),
                       "status": rec["math"].get("status")}
                for name, rec in w["variants"].items()},
            "engine_verified": {
                k: {"status": v.get("status"),
                    "levels": (v.get("verification") or {}).get("levels"),
                    "initial_hand_ids": v.get("initial_hand_ids")}
                for k, v in w["live_engine_verification"].items()},
            "search_not_found": "none for core/substitutes in live run",
            "budget_exhausted": {
                k: v.get("budget") for k, v in
                w["live_engine_verification"].items() if v.get("budget")},
            "proven_unreachable": {
                "no_activator": "route requires one of 4 cards; no activator "
                                "gives F(h)=0 for all h and P_T_infinity=1"},
        },
    }
