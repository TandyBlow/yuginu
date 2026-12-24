"""Paired experiment aggregation with unknown-preserving delta bounds."""
KNOWN_OUTCOME = ("WIN_SELF", "WIN_OPP", "DRAW")


def _count(items):
    out = {}
    for x in items:
        k = x.get("status", "MISSING")
        out[k] = out.get(k, 0) + 1
    return out


def summarize_pair(pair, samples):
    n = len(samples)
    stats = {"pair": pair["name"], "note": pair["note"], "samples": n,
             "base_deck": pair["base_deck"], "mod_deck": pair["mod_deck"],
             "opp_deck": pair["opp_deck"]}
    for side in ("base", "mod"):
        roll = [s[side]["rollout"] for s in samples]
        counts = {}
        for r in roll:
            counts[r["status"]] = counts.get(r["status"], 0) + 1
        cl = [s[side].get("current_lethal", {}) for s in samples]
        inf = [s[side].get("interference_one", {}) for s in samples]
        th = [s[side].get("next_turn_threat", {}) for s in samples]
        stats[side] = {
            "rollout_status_counts": counts,
            "wins": counts.get("WIN_SELF", 0),
            "losses": counts.get("WIN_OPP", 0),
            "draws": counts.get("DRAW", 0),
            "continues": counts.get("TURN_LIMIT", 0) + counts.get("ENDED", 0),
            "unknowns": sum(v for k, v in counts.items()
                            if k not in KNOWN_OUTCOME + ("TURN_LIMIT", "ENDED")),
            "win_rate_all_samples": round(counts.get("WIN_SELF", 0) / n, 4)
            if n else 0.0,
            "lethal_status_counts": _count(cl),
            "guarantee_status_counts": _count(inf),
            "threat_status_counts": _count(th),
            "lethal_expansions": sum(x.get("expansions") or 0 for x in cl),
            "mean_lethal_sec": round(sum(x.get("elapsed_sec", 0) for x in cl)
                                     / n, 4) if n else 0.0,
            "mean_threat_sec": round(sum(x.get("elapsed_sec", 0) for x in th)
                                     / n, 4) if n else 0.0,
            "replay_failures": sum(1 for r in roll
                                   if r.get("replay_ok") is False),
            "fallback_scripts": sorted({c for r in roll
                                        for c in r.get("fallback_scripts", [])}),
        }
    known_diff = 0
    unknown_pairs = 0
    changes = []
    for s in samples:
        rb, rm = s["base"]["rollout"], s["mod"]["rollout"]
        if rb["status"] in KNOWN_OUTCOME and rm["status"] in KNOWN_OUTCOME:
            known_diff += ((1 if rm["status"] == "WIN_SELF" else 0)
                           - (1 if rb["status"] == "WIN_SELF" else 0))
        else:
            unknown_pairs += 1
        reason = []
        if rb["status"] != rm["status"]:
            reason.append("rollout_outcome_changed")
        for key in ("current_lethal", "interference_one", "next_turn_threat"):
            if (s["base"].get(key, {}).get("status")
                    != s["mod"].get(key, {}).get("status")):
                reason.append(key + "_changed")
        if reason:
            changes.append({
                "seed": s["seed"], "reasons": reason,
                "base_rollout": rb["status"], "mod_rollout": rm["status"],
                "base_lethal": s["base"].get("current_lethal", {}).get("status"),
                "mod_lethal": s["mod"].get("current_lethal", {}).get("status"),
                "base_threat": s["base"].get("next_turn_threat", {}).get("status"),
                "mod_threat": s["mod"].get("next_turn_threat", {}).get("status")})
    stats["paired_win_rate_diff"] = {
        "observed_mod_minus_base": round(known_diff / n, 4) if n else 0.0,
        "known_pairs": n - unknown_pairs,
        "incomplete_pairs": unknown_pairs,
        "lower_bound": round((known_diff - unknown_pairs) / n, 4) if n else 0.0,
        "upper_bound": round((known_diff + unknown_pairs) / n, 4) if n else 0.0,
        "note": "unknown/continue pairs kept in denominator; interval covers "
                "all assignments of their paired outcome differences",
    }
    stats["outcome_changes"] = changes[:20]
    stats["change_count"] = len(changes)
    return stats
