"""Copy-limit, ban, starter-fixed and lflist experiments for Experiment E."""
from pathlib import Path

from . import deck as D
from . import paths as P
from .exp_e_util import best_le

LFLIST = "D:/software/MDPro3/Data/lflist.conf"
SECTION = "!2026.1"
POOL_LIMIT = list(D.CANDIDATES_5) + [D.ADDON, D.EQUATION, D.MAGE]


def _parse_lflist():
    txt = Path(LFLIST).read_text(encoding="utf8", errors="replace")
    cur, all_lim = None, {}
    for ln in txt.splitlines():
        s = ln.strip()
        if s.startswith("!"):
            cur = s
            continue
        if cur != SECTION or not s or s.startswith("#"):
            continue
        parts = s.split()
        if len(parts) >= 2 and parts[0].isdigit():
            all_lim[int(parts[0])] = int(parts[1])
    limits = {}
    for c in POOL_LIMIT:
        limits[str(c)] = {"name": P.name(c), "in_list": c in all_lim,
                          "limit": all_lim.get(c, 3),
                          "raw": all_lim.get(c)}
    return {"path": LFLIST, "section": SECTION, "pool": limits,
            "n_entries": len(all_lim)}


def _all_diff(r):
    return all(int(r[f"x{i}"]) <= 1 for i in range(5)) and \
        int(r["s_eq"]) <= 1 and int(r["s_m"]) <= 1


def _bans():
    return {
        "ban_circular_x0": lambda r: int(r["x0"]) == 0,
        "ban_mining_x4": lambda r: int(r["x4"]) == 0,
        "ban_equation": lambda r: int(r["s_eq"]) == 0,
        "ban_mage": lambda r: int(r["s_m"]) == 0,
        "ban_both_supports": lambda r: int(r["s_eq"]) == 0 and
        int(r["s_m"]) == 0,
        "all_different_components": _all_diff,
    }


def limits_bans(g5, g6=None):
    r5 = g5["rows"]
    lim_rows, cases = [], []
    for lim in (3, 2, 1):
        def f(r, lim=lim):
            return all(int(r[f"x{i}"]) <= lim for i in range(5)) and \
                int(r["s_eq"]) <= lim and int(r["s_m"]) <= lim
        for B in (8, 12, 16, 99):
            cases.append({"experiment": f"copy_limit_{lim}", "budget": B,
                          "best": best_le(r5, B, filt=f, nx=5)})
    for i in range(5):
        def f(r, i=i):
            return int(r[f"x{i}"]) == 1
        for B in (12, 16, 99):
            cases.append({"experiment": f"starter_{i}_exact_1",
                          "budget": B, "best": best_le(r5, B, filt=f,
                                                       nx=5)})
    for name, f in _bans().items():
        for B in (12, 16, 99):
            cases.append({"experiment": name, "budget": B,
                          "best": best_le(r5, B, filt=f, nx=5)})
    for c in cases:
        b = c["best"]
        lim_rows.append({"experiment": c["experiment"],
                         "budget": c["budget"], "slots": b["slots"],
                         "cfg": ",".join(str(x) for x in b["cfg"]),
                         "numerator": b["numerator"],
                         "probability": b["probability"],
                         "cards": b["cards"]})
    return cases, lim_rows


def lflist_check(g5):
    info = _parse_lflist()
    lims = {int(k): v["limit"] for k, v in info["pool"].items()}
    r5 = g5["rows"]
    cases = []
    for B in (8, 12, 16, 99):
        def f(r):
            vals = [int(r[f"x{i}"]) for i in range(5)] + [
                int(r["s_eq"]), int(r["s_m"])]
            cids = list(D.CANDIDATES_5) + [D.EQUATION, D.MAGE]
            return all(v <= lims.get(c, 3) for v, c in zip(vals, cids))
        cases.append({"budget": B, "best": best_le(r5, B, filt=f, nx=5)})
    return {"lflist": info, "cases": cases,
            "note": "file read only; unmodified; section !2026.1; "
                    "MDPro3 default 3 for absent codes"}
