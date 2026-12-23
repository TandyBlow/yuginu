"""Model 4: first-reach time T_G, truncated expectation R_H and distribution."""
import time
from fractions import Fraction
from math import comb, factorial

from .hand_combos import clean_deck


def _vec_key(types, vec):
    return tuple(vec)


def _hand_with(initial, types, vec):
    h = dict(initial)
    for name, n in zip(types, vec):
        if n:
            h[name] = h.get(name, 0) + n
    return h


def _rem_with(deck, types, vec):
    r = dict(deck)
    for name, n in zip(types, vec):
        if n:
            r[name] = r.get(name, 0) - n
            if r[name] == 0:
                del r[name]
    return r


def _all_vectors(counts):
    n = len(counts)
    cur = [0] * n

    def rec(i):
        if i == n:
            yield tuple(cur)
            return
        for v in range(counts[i] + 1):
            cur[i] = v
            yield from rec(i + 1)

    yield from rec(0)


def _frac_prob(x):
    return round(float(x), 10)


def waiting_exact(feasible_fn, initial_hand, remaining_deck, *,
                  H_values=(0, 1, 2, 3, 4, 5, 8, 10, 15, 20)):
    """Exact first-hit over random permutations; non-monotone supported."""
    t0 = time.perf_counter()
    deck = clean_deck(remaining_deck)
    types = sorted(deck)
    counts = [deck[t] for t in types]
    N = sum(counts)
    state_count = 1
    for c in counts:
        state_count *= (c + 1)
    if state_count > 300000:
        return {"status": "too_many_states", "state_vectors": state_count,
                "elapsed_sec": round(time.perf_counter() - t0, 4)}
    status = {}
    immediate_w = {"reachable": [0] * (N + 1),
                   "unreachable": [0] * (N + 1),
                   "unknown": [0] * (N + 1)}
    immediate_d = [comb(N, k) for k in range(N + 1)]
    for vec in _all_vectors(counts):
        k = sum(vec)
        st = feasible_fn(_hand_with(initial_hand, types, vec),
                         _rem_with(deck, types, vec))
        status[vec] = st
        if st not in immediate_w:
            st = "unknown"
        w = 1
        for n, v in zip(counts, vec):
            w *= comb(n, v)
        immediate_w[st][k] += w
    # First-hit DP over ordered physical prefixes.
    zero_vec = tuple(0 for _ in counts)
    hit = [0] * (N + 1)
    not_hit = {}
    if status[zero_vec] == "reachable":
        hit[0] = 1
    elif status[zero_vec] == "unreachable":
        not_hit[zero_vec] = 1
    else:
        not_hit[zero_vec] = 1  # unknown handled as non-hit with flag below
    not_hit_totals = [0] * (N + 1)
    not_hit_totals[0] = sum(not_hit.values())
    for k in range(0, N):
        nxt = {}
        for vec, w in not_hit.items():
            for i, n_i in enumerate(counts):
                rem_i = n_i - vec[i]
                if rem_i <= 0:
                    continue
                v2 = list(vec); v2[i] += 1; v2 = tuple(v2)
                w2 = w * rem_i
                st = status[v2]
                if st == "reachable":
                    hit[k + 1] += w2
                else:
                    nxt[v2] = nxt.get(v2, 0) + w2
        not_hit = nxt
        not_hit_totals[k + 1] = sum(not_hit.values())
    falling = [1] * (N + 1)
    for k in range(1, N + 1):
        falling[k] = falling[k - 1] * (N - k + 1)
    p_hit = [Fraction(hit[k], falling[k]) if falling[k] else Fraction(0)
             for k in range(N + 1)]
    p_gt = [Fraction(not_hit_totals[k], falling[k]) if falling[k] else Fraction(0)
            for k in range(N + 1)]
    ever = []
    acc = Fraction(0)
    for k in range(N + 1):
        acc += p_hit[k]
        ever.append(acc)
    p_inf = p_gt[N]
    if status[zero_vec] == "unknown" or any(s == "unknown" for s in status.values()):
        unknown_present = True
    else:
        unknown_present = False
    # Verify total probability and truncated expectation identity.
    total_prob = ever[N] + p_inf
    imm = {}
    for k in range(N + 1):
        d = immediate_d[k]
        imm[k] = {s: (round(immediate_w[s][k] / d, 10) if d else 0.0)
                  for s in immediate_w}
    hs = sorted(set(int(h) for h in H_values))
    r_by_h = {}
    for H in hs:
        # R_H = sum_{k=0}^{H-1} P(T_G > k)
        ident = Fraction(0)
        for k in range(max(0, H)):
            ident += p_gt[k] if k <= N else p_inf
        direct = Fraction(0)
        for k in range(N + 1):
            direct += min(k, H) * p_hit[k]
        direct += H * p_inf
        r_by_h[str(H)] = {
            "H": H, "R_H": _frac_prob(ident),
            "R_H_fraction": str(ident),
            "identity_direct": _frac_prob(direct),
            "identity_ok": (ident == direct),
            "P_T_le_H": _frac_prob(ever[min(H, N)]),
            "P_T_gt_H": _frac_prob(p_gt[H] if H <= N else p_inf),
            "P_unknown_state_mass": (
                round(sum(immediate_w["unknown"][:min(H, N) + 1]) /
                      max(1, sum(immediate_d[:min(H, N) + 1])), 10)
                if unknown_present else 0.0),
        }
    first_hit = {}
    for k in range(N + 1):
        if p_hit[k] != 0 or k <= min(N, 5):
            first_hit[str(k)] = _frac_prob(p_hit[k])
    return {
        "status": "ok", "N": N, "types": types, "counts": counts,
        "first_hit_probability": first_hit,
        "P_T_infinity": _frac_prob(p_inf),
        "P_T_infinity_fraction": str(p_inf),
        "ever_reachable_within": {
            str(k): _frac_prob(ever[k]) for k in range(N + 1)},
        "P_T_gt_k": {str(k): _frac_prob(p_gt[k]) for k in range(N + 1)},
        "immediate_reachability_by_k": {
            str(k): imm[k] for k in range(N + 1)},
        "H_sensitivity": r_by_h,
        "total_probability_check": _frac_prob(total_prob),
        "probability_sums_to_one": total_prob == 1,
        "non_monotone_immediate": _is_nonmonotone(imm),
        "has_unknown_statuses": unknown_present,
        "unknown_state_probability": (
            round(sum(immediate_w["unknown"]) /
                  max(1, sum(immediate_d)), 10) if unknown_present else 0.0),
        "proven_unreachable_probability_P_T_inf": _frac_prob(p_inf),
        "state_vectors": state_count,
        "feasibility_checks": len(status),
        "elapsed_sec": round(time.perf_counter() - t0, 4),
    }


def _is_nonmonotone(imm):
    seq = [imm[k]["reachable"] for k in sorted(imm, key=int)]
    return any(b < a - 1e-12 for a, b in zip(seq, seq[1:]))


def expected_first_success(N, M):
    """Closed form for N remaining cards with M effective: (N+1)/(M+1)."""
    if M <= 0:
        return None
    return (N + 1) / (M + 1)


def expected_rth_success(N, M, r):
    if M < r:
        return None
    return r * (N + 1) / (M + 1)
