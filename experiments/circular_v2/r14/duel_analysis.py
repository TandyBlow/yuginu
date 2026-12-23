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


def pairwise_agreement(mv, tv, names, tol=1e-4):
    inv = ties = pairs = 0
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a, b = names[i], names[j]
            dm = mv[a] - mv[b]
            dt = tv[a] - tv[b]
            if abs(dm) <= tol:
                if abs(dt) > tol:
                    ties += 1
                continue
            if abs(dt) <= tol:
                continue
            pairs += 1
            if dm * dt < 0:
                inv += 1
    return None, inv, ties, pairs


def find_counterexamples(results, names):
    out = {"faster_wait_lower_win": [], "higher_expansion_more_interruptible": [],
           "higher_ca_lower_win": []}
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a, b = names[i], names[j]
            ra, rb = results[a], results[b]
            wa = ra["tactical"]["R_H"]["4"]
            wb = rb["tactical"]["R_H"]["4"]
            wa_win_r = ra["true"]["true_win_vs_random"]["p_self_win"]
            wb_win_r = rb["true"]["true_win_vs_random"]["p_self_win"]
            wa_win_a = ra["true"]["true_win_vs_adversarial"]["p_self_win"]
            wb_win_a = rb["true"]["true_win_vs_adversarial"]["p_self_win"]
            # faster wait (lower R_H) but lower win vs random or adversarial
            if (wa < wb - 1e-9 and wa_win_a < wb_win_a - 1e-9) or \
                    (wb < wa - 1e-9 and wb_win_a < wa_win_a - 1e-9):
                faster, slower = (a, b) if wa < wb else (b, a)
                out["faster_wait_lower_win"].append({
                    "faster_wait_deck": faster, "slower_wait_deck": slower,
                    "R_H4_faster": results[faster]["tactical"]["R_H"]["4"],
                    "R_H4_slower": results[slower]["tactical"]["R_H"]["4"],
                    "win_adv_faster": results[faster]["true"]["true_win_vs_adversarial"]["p_self_win"],
                    "win_adv_slower": results[slower]["true"]["true_win_vs_adversarial"]["p_self_win"],
                })
            # higher F but lower adversarial win / larger interruption drop
            fa = ra["tactical"]["F_hand3"]; fb = rb["tactical"]["F_hand3"]
            dropa = wa_win_r - wa_win_a; dropb = wb_win_r - wb_win_a
            if fa > fb + 1e-9 and wa_win_a < wb_win_a - 1e-9 and dropa > dropb:
                out["higher_expansion_more_interruptible"].append({
                    "high_expansion_deck": a, "resilient_deck": b,
                    "F_high": fa, "F_resilient": fb,
                    "win_random_high": wa_win_r, "win_random_resilient": wb_win_r,
                    "win_adv_high": wa_win_a, "win_adv_resilient": wb_win_a,
                    "interruption_drop_high": round(dropa, 6),
                    "interruption_drop_resilient": round(dropb, 6),
                })
            # higher visible CA but lower win
            caa = ra["true"]["true_win_vs_random"]["expected_terminal_visible_ca"]
            cab = rb["true"]["true_win_vs_random"]["expected_terminal_visible_ca"]
            if caa > cab + 1e-9 and wa_win_r < wb_win_r - 1e-9:
                out["higher_ca_lower_win"].append({
                    "high_ca_deck": a, "winning_deck": b,
                    "ca_high": caa, "ca_winning": cab,
                    "win_random_high": wa_win_r, "win_random_winning": wb_win_r,
                })
            if cab > caa + 1e-9 and wb_win_r < wa_win_r - 1e-9:
                out["higher_ca_lower_win"].append({
                    "high_ca_deck": b, "winning_deck": a,
                    "ca_high": cab, "ca_winning": caa,
                    "win_random_high": wb_win_r, "win_random_winning": wa_win_r,
                })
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
