"""Corrected, orientation-symmetric recomputation of R14 frozen duel statistics."""
import itertools

from . import common
from .r14_ranking import TOL, TARGETS, ca, gap, rank_all, win


def _dedup_append(out, seen, key, a, b, rec):
    canon = (key, a, b) if a <= b else (key, b, a)
    if canon in seen:
        return
    seen.add(canon)
    out[key].append(rec)


def find_counterexamples_fixed(results):
    names = sorted(results)
    keys = [
        "faster_wait4_lower_random_win",
        "faster_wait4_lower_adversarial_win",
        "faster_wait4_lower_full_info_win",
        "higher_expansion_lower_random_win",
        "higher_expansion_lower_adversarial_win",
        "higher_expansion_lower_full_info_win",
        "higher_expansion_lower_adversarial_win_larger_opponent_policy_gap",
        "higher_ca_lower_random_win_same_config",
        "higher_ca_lower_adversarial_win_same_config",
        "higher_ca_lower_full_info_win_same_config",
    ]
    out = {k: [] for k in keys}
    seen = set()
    short = {"true_win_vs_random": "random",
             "true_win_vs_adversarial": "adversarial",
             "true_win_public_minimax": "full_info"}
    for a, b in itertools.combinations(names, 2):
        ra, rb = results[a], results[b]
        for label, cfg in TARGETS.items():
            wa, wb = win(ra, cfg), win(rb, cfg)
            s = short[cfg]
            if wa < wb - TOL:
                hi, lo, rh, rl = a, b, ra, rb
            elif wb < wa - TOL:
                hi, lo, rh, rl = b, a, rb, ra
            else:
                hi = None
            if hi is not None:
                r_w = rh["tactical"]["R_H"]["4"]
                w_w = rl["tactical"]["R_H"]["4"]
                if r_w < w_w - TOL:
                    _dedup_append(out, seen, "faster_wait4_lower_%s_win" % s,
                                  hi, lo, {
                        "faster_wait_deck": hi, "slower_wait_deck": lo,
                        "R_H4_faster": r_w, "R_H4_slower": w_w,
                        "win_faster": win(rh, cfg), "win_slower": win(rl, cfg),
                        "target": label})
                fh, fl = rh["tactical"]["F_hand3"], rl["tactical"]["F_hand3"]
                if fh > fl + TOL:
                    _dedup_append(out, seen,
                                  "higher_expansion_lower_%s_win" % s,
                                  hi, lo, {
                        "high_expansion_deck": hi, "winning_deck": lo,
                        "F_high": fh, "F_low": fl,
                        "win_high": win(rh, cfg), "win_winning": win(rl, cfg),
                        "target": label})
                if cfg == "true_win_vs_adversarial" and fh > fl + TOL and \
                        gap(rh) > gap(rl) + TOL:
                    _dedup_append(
                        out, seen,
                        "higher_expansion_lower_adversarial_win_larger_opponent_policy_gap",
                        hi, lo, {
                            "high_expansion_deck": hi, "resilient_deck": lo,
                            "F_high": fh, "F_resilient": fl,
                            "win_random_high": win(rh, "true_win_vs_random"),
                            "win_random_resilient": win(rl, "true_win_vs_random"),
                            "win_adv_high": win(rh, "true_win_vs_adversarial"),
                            "win_adv_resilient": win(rl, "true_win_vs_adversarial"),
                            "opponent_policy_gap_high": round(gap(rh), 6),
                            "opponent_policy_gap_resilient":
                                round(gap(rl), 6)})
            cah, cal = ca(ra, cfg), ca(rb, cfg)
            if cah > cal + TOL and wa < wb - TOL:
                hi, lo, rh, rl = a, b, ra, rb
            elif cal > cah + TOL and wb < wa - TOL:
                hi, lo, rh, rl = b, a, rb, ra
            else:
                hi = None
            if hi is not None:
                _dedup_append(out, seen, "higher_ca_lower_%s_win_same_config" % s,
                              hi, lo, {
                    "high_ca_deck": hi, "winning_deck": lo,
                    "ca_high": ca(rh, cfg), "ca_winning": ca(rl, cfg),
                    "win_high": win(rh, cfg), "win_winning": win(rl, cfg),
                    "target": label})
    return {"counts": {k: len(v) for k, v in out.items()}, "items": out,
            "definitions": {
                "opponent_policy_gap": "win_vs_random_opponent - win_vs_own_win_maximizing_opponent under the same greedy self policy; an opponent-policy condition difference, not a single-interference causal effect.",
                "orientation": "Every unordered pair is checked in both directions.",
                "ties": "Strict inequalities with tol=1e-9; ties are excluded."}}


def legacy_counts(results):
    names = sorted(results)
    old_higher = old_ca = 0
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a, b = names[i], names[j]
            ra, rb = results[a], results[b]
            wa = win(ra, "true_win_vs_adversarial")
            wb = win(rb, "true_win_vs_adversarial")
            fa, fb = ra["tactical"]["F_hand3"], rb["tactical"]["F_hand3"]
            dropa = win(ra, "true_win_vs_random") - wa
            dropb = win(rb, "true_win_vs_random") - wb
            if fa > fb + TOL and wa < wb - TOL and dropa > dropb + TOL:
                old_higher += 1
            caa = ca(ra, "true_win_vs_random")
            cab = ca(rb, "true_win_vs_random")
            wra = win(ra, "true_win_vs_random")
            wrb = win(rb, "true_win_vs_random")
            if (caa > cab + TOL and wra < wrb - TOL) or \
                    (cab > caa + TOL and wrb < wra - TOL):
                old_ca += 1
    return {"legacy_higher_expansion_more_interruptible": old_higher,
            "legacy_higher_ca_lower_win": old_ca}


def run(out_dir=None, verbose=True):
    out_dir = common.ensure_dir(out_dir or common.OUT_DIR)
    path = common.R14_RESULTS / "duel_suite.json"
    suite = common.read_json(path)
    results = suite["results"]
    fixed = find_counterexamples_fixed(results)
    legacy = legacy_counts(results)
    ranking = rank_all(results)
    exp_key = ("higher_expansion_lower_adversarial_win_larger_"
               "opponent_policy_gap")
    out = {
        "schema": "r15_r14_statistics_corrected_v1",
        "source_frozen": str(path).replace("\\", "/"),
        "frozen_unchanged": True,
        "legacy_counts": legacy,
        "corrected_counts": fixed["counts"],
        "fix_delta": {
            "higher_expansion_category":
                fixed["counts"][exp_key] -
                legacy["legacy_higher_expansion_more_interruptible"],
            "explanation": "Old loop checked only fa>fb; reciprocal cases skipped."},
        "definitions": fixed["definitions"],
        "counterexample_items": fixed["items"],
        "corrected_ranking": ranking,
    }
    common.write_json(out_dir / "r14_statistics_corrected.json", out)
    if verbose:
        print("R14 corrected counts:", fixed["counts"])
        print("legacy:", legacy)
    return out
