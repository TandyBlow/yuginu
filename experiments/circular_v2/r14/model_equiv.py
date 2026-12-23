"""Model 3: equivalent hand count via inversion of F(D,G,h).

No monotonicity is imposed.  The caller receives either a unique bracket
root (with bounds), exact points, a plateau, an out-of-range/saturated
status, or a list of multiple crossings that cannot be collapsed to one
scalar.  Units belong to the specific deck curve (deck size and goal).
"""
TOL = 1e-12


def _points(curve):
    pts = []
    for item in curve:
        if isinstance(item, dict):
            h = item.get("h")
            p = item.get("probability", item.get("p"))
        else:
            h, p = item
        pts.append((float(h), float(p)))
    pts.sort()
    return pts


def monotonicity_report(curve):
    pts = _points(curve)
    inc = dec = flat = 0
    decreases = []
    increases = []
    for (h0, p0), (h1, p1) in zip(pts, pts[1:]):
        if p1 < p0 - TOL:
            dec += 1
            decreases.append({"from_h": h0, "to_h": h1, "p_from": p0,
                              "p_to": p1, "delta": p1 - p0})
        elif p1 > p0 + TOL:
            inc += 1
            increases.append({"from_h": h0, "to_h": h1, "p_from": p0,
                              "p_to": p1, "delta": p1 - p0})
        else:
            flat += 1
    if inc and dec:
        direction = "non_monotone"
    elif inc:
        direction = "nondecreasing"
    elif dec:
        direction = "nonincreasing"
    else:
        direction = "flat"
    return {"direction": direction, "increases": inc, "decreases": dec,
            "flat_steps": flat, "decrease_steps": decreases,
            "increase_steps": increases, "n_points": len(pts)}


def equivalent_hand_count(curve, p_target, *, deck_size=None,
                          allow_extrapolation=False):
    pts = _points(curve)
    if len(pts) < 2:
        return {"status": "insufficient_curve", "p_target": p_target,
                "invertible": False, "roots": [], "equivalents_h": []}
    hs = [h for h, _ in pts]
    ps = [p for _, p in pts]
    mono = monotonicity_report(pts)
    p_min, p_max = min(ps), max(ps)
    exact = [h for h, p in pts if abs(p - p_target) <= TOL]
    brackets = []
    for i in range(len(pts) - 1):
        h0, p0 = pts[i]
        h1, p1 = pts[i + 1]
        if abs(p1 - p0) <= TOL:
            continue
        if (p0 - p_target) * (p1 - p_target) < 0 or \
                abs(p0 - p_target) <= TOL or abs(p1 - p_target) <= TOL:
            t = (p_target - p0) / (p1 - p0)
            if -TOL <= t <= 1 + TOL:
                est = h0 + t * (h1 - h0)
                brackets.append({
                    "h_lower": h0, "h_upper": h1,
                    "p_lower": p0, "p_upper": p1,
                    "linear_root": round(est, 8),
                    "bracket_width": h1 - h0,
                    "local_slope_dp_per_h": round(p1 - p0, 10),
                })
    plateau = []
    for i in range(len(pts)):
        if abs(ps[i] - p_target) <= TOL:
            plateau.append(hs[i])
    if p_target < p_min - TOL or p_target > p_max + TOL:
        return {
            "status": "out_of_range", "p_target": p_target,
            "p_range": [p_min, p_max], "invertible": False,
            "roots": [], "equivalents_h": [], "bracket": None,
            "monotonicity": mono, "deck_size": deck_size,
            "reason": "target probability outside the achieved F(h) range",
        }
    roots = sorted(set([round(x, 8) for x in exact] +
                       [b["linear_root"] for b in brackets]))
    # Plateau endpoints dedup
    unique_roots = []
    for r in roots:
        if not unique_roots or abs(r - unique_roots[-1]) > 1e-6:
            unique_roots.append(r)
    if len(plateau) > 1 and len(brackets) == 0:
        return {
            "status": "plateau", "p_target": p_target,
            "equivalents_h": plateau,
            "plateau_interval": [min(plateau), max(plateau)],
            "invertible": False, "ambiguous": True, "roots": unique_roots,
            "bracket": None, "monotonicity": mono, "deck_size": deck_size,
            "reason": "several hand sizes share the same probability",
        }
    if len(unique_roots) == 0:
        return {
            "status": "no_root", "p_target": p_target,
            "invertible": False, "roots": [], "equivalents_h": [],
            "bracket": brackets[0] if brackets else None,
            "monotonicity": mono, "deck_size": deck_size,
            "reason": "no sign change bracket found in discrete curve",
        }
    if len(unique_roots) > 1:
        return {
            "status": "multiple_roots", "p_target": p_target,
            "invertible": False, "ambiguous": True,
            "roots": unique_roots, "equivalents_h": unique_roots,
            "brackets": brackets, "plateau": plateau,
            "monotonicity": mono, "deck_size": deck_size,
            "reason": ("non-monotone or flat curve: several hand sizes "
                       "match target; refusing to pick one"),
        }
    if plateau and len(plateau) > 1:
        return {
            "status": "plateau_point", "p_target": p_target,
            "invertible": False, "ambiguous": True,
            "equivalents_h": plateau, "roots": unique_roots,
            "plateau_interval": [min(plateau), max(plateau)],
            "bracket": brackets[0] if brackets else None,
            "monotonicity": mono, "deck_size": deck_size,
        }
    if exact and not brackets:
        return {
            "status": "exact_point", "p_target": p_target,
            "invertible": True, "equivalent_h": float(exact[0]),
            "equivalents_h": [float(exact[0])], "roots": unique_roots,
            "bracket": None, "monotonicity": mono, "deck_size": deck_size,
            "interpolation": "none (integer point exact)",
        }
    b = min(brackets, key=lambda x: abs(x["linear_root"] - p_target))
    return {
        "status": "bracket_root", "p_target": p_target,
        "invertible": True, "equivalent_h": b["linear_root"],
        "equivalents_h": [b["linear_root"]], "roots": unique_roots,
        "bracket": b, "bounds": [b["h_lower"], b["h_upper"]],
        "monotonicity": mono, "deck_size": deck_size,
        "interpolation": ("linear within adjacent integer points; true "
                          "root under continuity is bounded by bracket"),
        "unit_note": ("equivalent hand count is in units of this deck "
                      "and goal; compare only within the same curve family"),
    }


def equivalent_change(base_curve, variant_curve, h0):
    """Translate variant F(h0) into an equivalent hand count on base curve."""
    vpts = {float(h): float(p) for h, p in _points(variant_curve)}
    if float(h0) in vpts:
        p_var = vpts[float(h0)]
    else:
        pts = _points(variant_curve)
        if not (pts[0][0] <= h0 <= pts[-1][0]):
            return {"status": "missing_h0", "h0": h0}
        for (ha, pa), (hb, pb) in zip(pts, pts[1:]):
            if ha <= h0 <= hb:
                t = (h0 - ha) / (hb - ha) if hb != ha else 0
                p_var = pa + t * (pb - pa)
                break
    inv = equivalent_hand_count(base_curve, p_var, deck_size=None)
    out = {"h0": h0, "variant_p_at_h0": round(p_var, 10),
           "inverse_on_base": inv}
    if inv.get("invertible"):
        out["equivalent_hand_change"] = round(inv["equivalent_h"] - h0, 8)
    else:
        out["equivalent_hand_change"] = None
    return out
