"""Corrected correlation/ranking statistics for R14 frozen duel suite."""
TOL = 1e-9
TARGETS = {
    "win_self_greedy_vs_opp_random": "true_win_vs_random",
    "win_self_greedy_vs_opp_own_win_maximizer": "true_win_vs_adversarial",
    "win_both_own_win_maximizers_full_info": "true_win_public_minimax",
}


def win(r, cfg):
    return r["true"][cfg]["p_self_win"]


def ca(r, cfg):
    return r["true"][cfg]["expected_terminal_visible_ca"]


def gap(r):
    """Opponent-policy gap, not a single-interference causal effect."""
    return win(r, "true_win_vs_random") - win(r, "true_win_vs_adversarial")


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
            while j + 1 < n and abs(v[order[j + 1]] - v[order[i]]) <= TOL:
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


def pairwise_agreement(mv, tv, names, tol=TOL):
    n = len(names)
    total_pairs = n * (n - 1) // 2
    inv = informative = m_ties = t_ties = both = 0
    for i in range(n):
        for j in range(i + 1, n):
            a, b = names[i], names[j]
            dm = mv[a] - mv[b]
            dt = tv[a] - tv[b]
            mt, tt = abs(dm) <= tol, abs(dt) <= tol
            if mt:
                m_ties += 1
            if tt:
                t_ties += 1
            if mt and tt:
                both += 1
                continue
            if mt or tt:
                continue
            informative += 1
            if dm * dt < 0:
                inv += 1
    return {
        "total_pairs": total_pairs,
        "pairs_compared": informative, "pairs_opposite": inv,
        "metric_tie_pairs": m_ties, "target_tie_pairs": t_ties,
        "both_tie_pairs": both,
        "ties_excluded_pairs": total_pairs - informative,
        "misjudgment_rate": round(inv / informative, 6) if informative else None,
    }


def rank_all(results):
    names = sorted(results)
    metrics = {
        "F_hand3": lambda n, cfg: results[n]["tactical"]["F_hand3"],
        "K_lower_better": lambda n, cfg: -float(results[n]["tactical"]["K"]),
        "equiv_hand_lower_better": lambda n, cfg: -float(
            results[n]["tactical"]["equiv_hand_needed"]),
        "R_H4_lower_better": lambda n, cfg: -float(
            results[n]["tactical"]["R_H"]["4"]),
        "visible_ca_matched_config": lambda n, cfg: ca(results[n], cfg),
        "legal_actions": lambda n, cfg: results[n]["tactical"][
            "legal_action_count"],
    }
    out = {}
    for tname, cfg in TARGETS.items():
        tv = {n: win(results[n], cfg) for n in names}
        out[tname] = {"config_in_suite": cfg, "metrics": {}}
        for mname, mf in metrics.items():
            mv = {n: mf(n, cfg) for n in names}
            sp = spearman([mv[n] for n in names], [tv[n] for n in names])
            row = pairwise_agreement(mv, tv, names)
            row["spearman"] = round(sp, 6) if sp is not None else None
            out[tname]["metrics"][mname] = row
    return out
