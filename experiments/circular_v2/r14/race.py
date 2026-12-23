"""Exact two-player race model for resource-distance non-additivity."""
from math import comb


def first_success_dist(N, M, r=1):
    """P(T=k) for drawing until the r-th success; returns dict k->prob."""
    if M < r or r < 1:
        return {}
    den = comb(N, M)
    out = {}
    for k in range(r, N + 1):
        num = comb(k - 1, r - 1) * comb(N - k, M - r)
        if num > 0:
            out[k] = num / den
    return out


def _tails(dist, N):
    tail_ge = {}
    tail_gt = {}
    for k in range(1, N + 2):
        tail_ge[k] = sum(p for j, p in dist.items() if j >= k)
        tail_gt[k] = sum(p for j, p in dist.items() if j > k)
    return tail_ge, tail_gt


def race_prob(Ns, Ms, rs, No, Mo, ro, H):
    """Self moves first each round; horizon H rounds; draws/losses allowed."""
    ds = first_success_dist(Ns, Ms, rs)
    do = first_success_dist(No, Mo, ro)
    s_ge, s_gt = _tails(ds, Ns)
    o_ge, o_gt = _tails(do, No)
    p_self = sum(ds.get(k, 0.0) * o_ge.get(k, 0.0)
                 for k in range(1, min(H, Ns) + 1))
    p_opp = sum(do.get(k, 0.0) * s_gt.get(k, 0.0)
                for k in range(1, min(H, No) + 1))
    p_draw = 1.0 - p_self - p_opp
    return {
        "p_self_win": round(p_self, 10),
        "p_opp_win": round(p_opp, 10),
        "p_draw": round(max(0.0, p_draw), 10),
        "E_T_self": (Ns + 1) * rs / (Ms + 1) if Ms >= rs else None,
        "E_T_opp": (No + 1) * ro / (Mo + 1) if Mo >= ro else None,
    }


def intervention_effects(base, self_improve=None, opp_delay=None):
    """base: dict Ns,Ms,rs,No,Mo,ro,H. Returns base/improved win deltas."""
    b = race_prob(**base)
    si = None
    if self_improve:
        kw = dict(base); kw.update(self_improve)
        v = race_prob(**kw)
        si = {"config": kw, "result": v,
              "delta_self_win": round(v["p_self_win"] - b["p_self_win"], 10),
              "delta_E_T_self": (None if v["E_T_self"] is None or
                                 b["E_T_self"] is None else
                                 round(v["E_T_self"] - b["E_T_self"], 8))}
    od = None
    if opp_delay:
        kw = dict(base); kw.update(opp_delay)
        v = race_prob(**kw)
        od = {"config": kw, "result": v,
              "delta_self_win": round(v["p_self_win"] - b["p_self_win"], 10),
              "delta_E_T_opp": (None if v["E_T_opp"] is None or
                                b["E_T_opp"] is None else
                                round(v["E_T_opp"] - b["E_T_opp"], 8))}
    return {"base": b, "self_improve": si, "opp_delay": od}


def scan_non_additivity():
    rows = []
    for Ns in (8, 10, 12):
        for Ms in (1, 2, 3):
            for Mo in (2, 3):
                for H in (2, 3, 4, 6, 8):
                    base = {"Ns": Ns, "Ms": Ms, "rs": 1,
                            "No": Ns, "Mo": Mo, "ro": 1, "H": H}
                    if Ms + 1 <= Ns and Mo - 1 >= 1:
                        eff = intervention_effects(
                            base, self_improve={"Ms": Ms + 1},
                            opp_delay={"Mo": Mo - 1})
                        si = eff["self_improve"]["delta_self_win"]
                        od = eff["opp_delay"]["delta_self_win"]
                        rows.append({
                            "Ns": Ns, "Ms": Ms, "Mo": Mo, "H": H,
                            "delta_self_win_from_self_improve": si,
                            "delta_self_win_from_opp_delay": od,
                            "self_improve_better": si > od,
                            "opp_delay_better": od > si,
                            "equal": abs(si - od) < 1e-12,
                            "delta_E_T_self": eff["self_improve"][
                                "delta_E_T_self"],
                            "delta_E_T_opp": eff["opp_delay"][
                                "delta_E_T_opp"],
                        })
    return rows
