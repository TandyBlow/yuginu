"""Closed-form hand probabilities and waiting draws for real route templates."""
from math import comb


def _frac(num, den):
    return num / den if den else 0.0


def p_at_least_one(N, M, h):
    if h < 0 or h > N:
        return 0.0
    if h == 0:
        return 0.0
    if N - M < h:
        return 1.0
    return 1.0 - comb(N - M, h) / comb(N, h)


def p_core_plus_optional(N, core_k, optional_a, h):
    """All core specific cards and >=1 of optional_a specific cards in h."""
    if h < core_k:
        return 0.0
    den = comb(N, h)
    all_core = comb(N - core_k, h - core_k) if N - core_k >= h - core_k else 0
    no_opt = (comb(N - core_k - optional_a, h - core_k)
              if N - core_k - optional_a >= h - core_k else 0)
    return _frac(all_core - no_opt, den)


def p_groups(N, group_copies, h):
    """Exact P(hand of h contains >=1 card from each independent group)."""
    if h < 0 or h > N:
        return 0.0
    if any(int(c) <= 0 for c in group_copies):
        return 0.0
    den = comb(N, h)
    k = len(group_copies)
    total = 0
    for mask in range(1 << k):
        removed = 0
        bits = 0
        for i in range(k):
            if mask & (1 << i):
                removed += int(group_copies[i])
                bits += 1
        if N - removed >= h:
            term = comb(N - removed, h)
            total += (-1) ** bits * term
    return _frac(total, den)


def groups_waiting(N, group_copies, opening=5,
                   H_values=(1, 2, 3, 5, 10)):
    f = lambda h: p_groups(N, group_copies, h)
    curve = [{"h": h, "probability": round(f(h), 10)} for h in range(0, 7)]
    if any(int(c) <= 0 for c in group_copies):
        return {"status": "proven_unreachable_route_requirement",
                "F_curve": curve, "K": None, "P_T_infinity": 1.0,
                "H_sensitivity": [], "first_hit_extra_draws": {}}
    w = wait_from_p(f, opening=opening, N=N, H_values=H_values)
    w["K"] = len(group_copies)
    w["F_curve"] = curve
    w["status"] = "exact_closed_form"
    return w


def wait_from_p(func, opening=5, N=40, H_values=(1, 2, 3, 5, 10)):
    """T = extra draws after opening until route feasible (monotone case)."""
    p0 = func(opening)
    first = {"0": round(p0, 10)}
    for k in range(1, N - opening + 1):
        p_hit = func(opening + k) - func(opening + k - 1)
        if p_hit > 1e-15 or k <= 3:
            first[str(k)] = round(max(0.0, p_hit), 10)
    sens = []
    for H in H_values:
        r_h = sum(max(0.0, 1.0 - func(opening + k)) for k in range(H))
        sens.append({"H": H, "R_H": round(r_h, 10),
                     "P_T_le_H": round(func(opening + H), 10),
                     "P_T_gt_H": round(max(0.0, 1.0 - func(opening + H)), 10)})
    return {"opening": opening, "first_hit_extra_draws": first,
            "H_sensitivity": sens,
            "P_T_infinity": 1.0 if func(N) < 1.0 - 1e-12 else 0.0,
            "P_T_infinity_note": "0 if full deck contains every required card"}


def zhanji_single_route(N, M, H_values=(1, 2, 3, 5, 10)):
    f = lambda h: p_at_least_one(N, M, h)
    curve = [{"h": h, "probability": round(f(h), 10)}
             for h in range(0, 7)]
    w = wait_from_p(f, opening=5, N=N, H_values=H_values)
    w["K"] = 1 if M > 0 else None
    w["F_curve"] = curve
    return w


def witch_route(N, core_k=3, optional_a=1, H_values=(1, 2, 3, 5, 10)):
    f = lambda h: p_core_plus_optional(N, core_k, optional_a, h)
    curve = [{"h": h, "probability": round(f(h), 10)}
             for h in range(0, 7)]
    w = wait_from_p(f, opening=5, N=N, H_values=H_values)
    w["K"] = core_k + 1 if optional_a > 0 else None
    w["F_curve"] = curve
    if optional_a == 0:
        w["P_T_infinity"] = 1.0
        w["status"] = "proven_unreachable_route_requirement"
    return w


def curve_points(curve):
    return [(int(r["h"]), float(r["probability"])) for r in curve]
