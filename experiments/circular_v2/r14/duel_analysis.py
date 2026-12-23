"""Rank statistics, counterexample detection, CSV and plots for MiniDuel."""
from . import common


def _write_csv(path, results):
    rows = []
    for name, rec in results.items():
        t, tr = rec["tactical"], rec["true"]
        rows.append({
            "deck": name, "K": t["K"], "F_hand3": t["F_hand3"],
            "equiv_hand": t["equiv_hand_needed"],
            "R_H4": t["R_H"]["4"], "R_H6": t["R_H"]["6"],
            "legal_actions": t["legal_action_count"],
            "expected_terminal_visible_ca":
                tr["true_win_vs_random"]["expected_terminal_visible_ca"],
            "win_vs_random": tr["true_win_vs_random"]["p_self_win"],
            "win_vs_adversarial": tr["true_win_vs_adversarial"]["p_self_win"],
            "win_public_minimax": tr["true_win_public_minimax"]["p_self_win"],
        })
    common.write_csv(path, rows)



def spearman(xs, ys):
    n = len(xs)
    if n < 3:
        return None
    def rank(v):
        order = sorted(range(n), key=lambda i: v[i])
        r = [0.0] * n
        i = 0
        while i < n:
            j = i
            while j + 1 < n and v[order[j + 1]] == v[order[i]]:
                j += 1
            avg = (i + j) / 2 + 1
            for k in range(i, j + 1):
                r[order[k]] = avg
            i = j + 1
        return r
    rx, ry = rank(xs), rank(ys)
    mx, my = sum(rx) / n, sum(ry) / n
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = (sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry)) ** 0.5
    return num / den if den else None


def pairwise_agreement(mv, tv, names, tol=1e-9):
    inv = ties = pairs = 0
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a, b = names[i], names[j]
            dm = mv[a] - mv[b]
            dt = tv[a] - tv[b]
            if abs(dm) <= tol:
                ties += 1
                continue
            if abs(dt) <= tol:
                continue
            pairs += 1
            if dm * dt < 0:
                inv += 1
    return None, inv, ties, pairs


def _pair_examples(a, b, ra, rb, out):
    eps = 1e-9
    targets = [("random", "true_win_vs_random"),
               ("adversarial", "true_win_vs_adversarial"),
               ("full_info", "true_win_public_minimax")]
    for short, cfg in targets:
        wa = ra["true"][cfg]["p_self_win"]
        wb = rb["true"][cfg]["p_self_win"]
        if wa < wb - eps:
            hi, lo, rh, rl = a, b, ra, rb
        elif wb < wa - eps:
            hi, lo, rh, rl = b, a, rb, ra
        else:
            hi = None
        if hi is not None:
            fh = rh["tactical"]["F_hand3"]; fl = rl["tactical"]["F_hand3"]
            if fh > fl + eps:
                out.setdefault("higher_expansion_lower_%s_win" % short, []).append({
                    "high_expansion_deck": hi, "winning_deck": lo,
                    "F_high": fh, "F_low": fl,
                    "win_high": rh["true"][cfg]["p_self_win"],
                    "win_winning": rl["true"][cfg]["p_self_win"]})
            if short == "adversarial" and fh > fl + eps:
                gh = (rh["true"]["true_win_vs_random"]["p_self_win"] -
                      rh["true"]["true_win_vs_adversarial"]["p_self_win"])
                gl = (rl["true"]["true_win_vs_random"]["p_self_win"] -
                      rl["true"]["true_win_vs_adversarial"]["p_self_win"])
                if gh > gl + eps:
                    out.setdefault(
                        "higher_expansion_lower_adversarial_win_larger_opponent_policy_gap",
                        []).append({
                            "high_expansion_deck": hi, "resilient_deck": lo,
                            "F_high": fh, "F_resilient": fl,
                            "opponent_policy_gap_high": round(gh, 6),
                            "opponent_policy_gap_resilient": round(gl, 6)})
            ca_h = rh["true"][cfg]["expected_terminal_visible_ca"]
            ca_l = rl["true"][cfg]["expected_terminal_visible_ca"]
            if ca_h > ca_l + eps:
                out.setdefault("higher_ca_lower_%s_win" % short, []).append({
                    "high_ca_deck": hi, "winning_deck": lo,
                    "ca_high": ca_h, "ca_low": ca_l,
                    "win_high": rh["true"][cfg]["p_self_win"],
                    "win_winning": rl["true"][cfg]["p_self_win"]})
            wr_h = rh["tactical"]["R_H"]["4"]; wr_l = rl["tactical"]["R_H"]["4"]
            if wr_h < wr_l - eps:
                out.setdefault("faster_wait4_lower_%s_win" % short, []).append({
                    "faster_wait_deck": hi, "slower_wait_deck": lo,
                    "R_H4_faster": wr_h, "R_H4_slower": wr_l,
                    "win_faster": rh["true"][cfg]["p_self_win"],
                    "win_slower": rl["true"][cfg]["p_self_win"]})


def find_counterexamples(results, names):
    """Symmetric (both orientations per unordered pair) corrected counters."""
    out = {}
    names = sorted(names)
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            _pair_examples(names[i], names[j], results[names[i]],
                           results[names[j]], out)
    return out


def _write_plot(out_dir, ref_pts, results):
    series = {"reference": [(h, p) for h, p in ref_pts]}
    for name in ("fragile_spells", "resilient_bodies", "search_engine",
                 "draw_engine"):
        if name in results:
            series[name] = [(r["h"], r["probability"])
                            for r in results[name]["tactical"]["F_curve"]]
    common.write_svg_lines(out_dir / "duel_F_curves.svg",
                           "MiniDuel 展开概率 F(h)（目标：big 在场）",
                           series, xlabel="初始手牌张数 h",
                           ylabel="F(D,G,h)")
    common.write_json(out_dir / "duel_win_rates.json", {
        name: {"random": rec["true"]["true_win_vs_random"]["p_self_win"],
               "adversarial": rec["true"]["true_win_vs_adversarial"]["p_self_win"],
               "public": rec["true"]["true_win_public_minimax"]["p_self_win"]}
        for name, rec in results.items()})


if __name__ == "__main__":
    import json as _json
    _res = run_suite(verbose=True)
    print(_json.dumps({"decks": len(_res["results"]),
                       "elapsed": _res["run"]}, ensure_ascii=False))
