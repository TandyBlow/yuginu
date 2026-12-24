"""R19 artifact checks: V_i(k), validation rows, hands/seeds, budget, extraction."""
import math
from collections import Counter

from ..r16 import decks
from ..r19 import paths as P19


def _load(name):
    return P19.read_json(P19.OUT / name)


def audit_v_table():
    vt = _load("v_table.json")
    out = {}
    for deck_key, doc in vt.items():
        rows = doc.get("rows") or []
        total = doc.get("total_numerator")
        parts_ok = all(r.get("partition_matches_total") for r in rows)
        comparisons = []
        for r in rows[:8]:
            copies = int(r.get("copies", 0))
            for k_s, cell in (r.get("v_by_k") or {}).items():
                k = int(k_s)
                share = cell["numerator"] / total if total else 0.0
                hyper = (math.comb(copies, k) * math.comb(40 - copies, 6 - k)
                         / math.comb(40, 6))
                comparisons.append({
                    "code": r["code"], "copies": copies, "k": k,
                    "conditional_share_of_winning_hands": round(share, 6),
                    "fixed_deck_hypergeom_pmf": round(hyper, 6),
                    "denominator_is_winning_hands": True})
        out[deck_key] = {
            "total_numerator": total, "rows": len(rows),
            "all_partition_matches_total": parts_ok,
            "definition": ("V_i(k) numerator = number of winning 6-card hands "
                           "of the fixed deck containing exactly k copies of i; "
                           "sum_k = total coverage; it is a conditional "
                           "distribution over winning hands, not "
                           "max_{D in F(i,k)} P(D)"),
            "example_conditional_vs_hypergeom": comparisons[:12]}
    return out


def audit_validation(db, subset_docs):
    cv = _load("constraint_validation.json")
    rows = cv["rounds"][0]["rows"]
    keys = [(r["tactic_id"], tuple(sorted(r["hand"]))) for r in rows]
    dup_groups = [[k for k, n in Counter(keys).items() if n > 1]]
    by_key = {}
    for r in rows:
        by_key.setdefault((r["tactic_id"], tuple(sorted(r["hand"]))), r)
    uniq = list(by_key.values())
    counts = Counter(r["class"] for r in rows)
    ucounts = Counter(r["class"] for r in uniq)
    random_ids = {t["tactic_id"] for t in db["tactics"]
                  if t.get("random_required")}
    subset_tn = [r for r in rows if r["source"] == "subset_experiment" and
                 r["class"] == "TN"]
    subset_tn_fullwin = [r for r in subset_tn if r.get("full_win")]
    subset_full_status = Counter(
        (r["case_id"], r["class"], r.get("full_win"))
        for r in rows if r["source"] == "subset_experiment")
    fp_rows = [r for r in rows if r["class"].startswith("FP")]
    neg_tp = [r for r in rows if r["source"] == "generated_swap_neg" and
              r["class"] == "TP"]
    return {
        "n_rows": len(rows), "n_unique_inputs": len(uniq),
        "duplicate_input_extra_rows": len(rows) - len(uniq),
        "duplicate_groups": len(dup_groups[0]),
        "class_counts_rows": dict(counts),
        "class_counts_unique": dict(ucounts),
        "accuracy_known_as_reported": 0.9808,
        "what_it_measures": ("agreement between DNF static clause and semantic "
                             "replay of the extracted historical route; TN only "
                             "means route replay failed, not that no winning "
                             "route exists"),
        "subset_experiment": {
            "tn_rows": len(subset_tn),
            "tn_with_full_replan_win": len(subset_tn_fullwin),
            "tn_with_full_status": {
                f"{k[0]}|{k[1]}|full_win={k[2]}": v
                for k, v in subset_full_status.items() if k[1] == "TN"},
            "tn_fullwin_examples": [
                {"tactic_id": r["tactic_id"], "case_id": r["case_id"],
                 "mask": r.get("mask"), "predicted": r["predicted"],
                 "semantic_engine_ok": r["engine_ok"]}
                for r in subset_tn_fullwin]},
        "fp_rows": [{"tactic_id": r["tactic_id"], "case_id": r["case_id"],
                     "source": r["source"], "predicted": r["predicted"],
                     "engine_ok": r["engine_ok"], "full_win": r.get("full_win"),
                     "reason": r.get("reason")} for r in fp_rows],
        "random_tactic_rows": sum(1 for r in rows
                                  if r["tactic_id"] in random_ids),
        "generated_swap_neg_TP": [
            {"tactic_id": r["tactic_id"], "case_id": r["case_id"],
             "hand": r["hand"], "reason": None} for r in neg_tp],
        "win_truth_counts": {
            "pred_true_and_win_confirmed": counts["TP"],
            "pred_true_and_not_win_confirmed": sum(
                1 for r in rows if r["predicted"] and not r["engine_ok"] and
                not r.get("full_win")),
            "pred_false_and_win_confirmed": len(subset_tn_fullwin),
            "pred_false_and_not_win_confirmed": sum(
                1 for r in rows if not r["predicted"] and not r["engine_ok"]
                and not r.get("full_win")),
            "note": ("removal/generated rows have no full replan and subset "
                     "negatives are mostly budget-exhausted; non-win is not "
                     "proven non-win")},
    }


def audit_hands_and_seeds(acc, q):
    cases = q["cases"]
    r18_seeds = {c["seed"] for c in cases}
    opt_rand_seeds = {101, 202}
    acc_seeds = sorted({r["seed"] for r in acc["records"]})
    mismatches = []
    bad_len = 0
    for r in acc["records"]:
        yd = decks.parse_ydk(r["self_deck"])
        if len(r.get("opening_hand") or []) != 6:
            bad_len += 1
        spec, meta = decks.build_initial_state(
            r["self_deck"], r["opp_deck"], seed=r["seed"], self_player=1)
        exp = list(meta["expected_self_opening"]) + [
            meta["expected_next_draw_self"]]
        if list(r["opening_hand"]) != exp:
            mismatches.append({"seed": r["seed"], "variant": r["variant"],
                               "profile": r["profile"]})
        hand_c = Counter(r["opening_hand"])
        deck_c = Counter(yd["main"])
        if any(hand_c[c] > deck_c[c] for c in hand_c):
            mismatches.append({"seed": r["seed"], "variant": r["variant"],
                               "profile": r["profile"], "reason": "hand>deck"})
    variants = sorted({(r["profile"], r["variant"]) for r in acc["records"]})
    return {
        "n_records": len(acc["records"]), "variants": variants,
        "opening_len_not_6": bad_len, "hand_mismatches": mismatches[:10],
        "hand_mismatch_count": len(mismatches),
        "same_seed_all_variants": len(acc_seeds) == 100,
        "seed_overlap": {
            "r18_cases": sorted(r18_seeds),
            "optimizer_random_starts": sorted(opt_rand_seeds),
            "acceptance": [min(acc_seeds), max(acc_seeds)],
            "r18_vs_acceptance": sorted(r18_seeds & set(acc_seeds)),
            "opt_vs_acceptance": sorted(opt_rand_seeds & set(acc_seeds))},
        "pairing_note": ("same seed across variants, but different decks "
                         "shuffle different card lists; pairs are matched by "
                         "RNG seed, not by identical opening hand"),
        "categories": dict(Counter(r["category"] for r in acc["records"])),
    }


def audit_budget(acc):
    exp = [r["expansions"] for r in acc["records"]
           if r.get("expansions") is not None]
    secs = [r["search_sec"] for r in acc["records"]
            if r.get("search_sec") is not None]
    return {
        "labeled_budget": acc.get("budget"),
        "labeled_time_limit": acc.get("time_limit"),
        "expansions_min": min(exp) if exp else None,
        "expansions_mean": round(sum(exp) / len(exp), 2) if exp else None,
        "expansions_max": max(exp) if exp else None,
        "expansions_ge_400": sum(1 for x in exp if x >= 400),
        "search_sec_mean": round(sum(secs) / len(secs), 3) if secs else None,
        "note": ("budget 400 was not reached: wall-clock 5s is the binding "
                 "limit (mean ~50-60 expansions); comparisons against R18 "
                 "400/5s are budget-label comparisons, not equal expansions"),
    }


def audit_extraction(db):
    rows = []
    for t in db["tactics"]:
        if not t.get("ok"):
            continue
        trials = (t.get("hand_requirement_experiment") or {}).get("trials") or {}
        hsum = sum(v.get("hand_count", 0) for v in trials.values())
        errs = sum(1 for v in trials.values() if "error" in v)
        rows.append({"tactic_id": t["tactic_id"], "case_id": t.get("case_id"),
                     "root_prefix_len": t.get("plan", {}).get("root_prefix_len"),
                     "trials": len(trials), "hand_count_sum": hsum,
                     "trial_errors": errs,
                     "hand_min_size": len(t.get("hand_min") or {})})
    bad = [r for r in rows if r["hand_count_sum"] != 6 or r["trial_errors"]]
    return {"tactics": rows, "affected": bad,
            "affected_count": len(bad),
            "note": ("prefix_len=0 tactics root_snap is the 5-card opening hand; "
                     "R19 added the initial 5-card deal draw as if it were the "
                     "turn draw, doubling counts and forcing empty hand_min")}
