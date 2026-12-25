"""Experiment E (part 2): automatic pool expansion + hill-climb optimizer."""
import time

from . import common as CM
from . import deck as D
from . import expand_index as EI
from . import paths as P
from .expand_opt import Ev, climb, starts

BUDGETS = (12, 16, 99)
POOL_SIZES = (8, 10, 15, 20)


def _cfg_dict(ev, cfg):
    return {c: int(v) for c, v in zip(ev.vars, cfg) if v}


def _best_from_grid(rows, B, nx):
    cand = [r for r in rows if int(r["slots"]) <= B]
    if not cand:
        return None, None
    mx = max(int(r["numerator"]) for r in cand)
    ties = [r for r in cand if int(r["numerator"]) == mx]
    rep = min(ties, key=lambda r: (int(r["slots"]),
                                   tuple(r[f"x{i}"] for i in range(nx)) +
                                   (r["s_eq"], r["s_m"])))
    d = {c: int(rep[f"x{i}"]) for i, c in enumerate(D.CANDIDATES_5)}
    if nx == 6:
        d[D.ADDON] = int(rep["x5"])
    d[D.EQUATION] = int(rep["s_eq"])
    d[D.MAGE] = int(rep["s_m"])
    return mx, d


def run(save=True, sizes=POOL_SIZES):
    t0 = time.time()
    db = CM.load_db()
    g5 = P.read_json(P.ensure() / "grid5.json")
    g6 = P.read_json(P.ensure() / "grid6.json")
    ranked = EI.rank_extras(db, n=20)
    extras = [r["cid"] for r in ranked["top"]]
    out = {"schema": "r253_exp_e_expand_v1", "db_version": db["version"],
           "resource_index": ranked, "pools": {}, "heuristic_gap": {},
           "unknown_note": ("expanded-pool extra cards are matched by "
                            "tactic filters; not individually engine "
                            "verified, so expanded probabilities are "
                            "model-only upper bounds"),
           "wall_s": None}
    ev5 = Ev(db, D.CANDIDATES_5)
    ev6 = Ev(db, list(D.CANDIDATES_5) + [D.ADDON])
    for B in BUDGETS:
        ex5, d5 = _best_from_grid(g5["rows"], B, 5)
        ex6, d6 = _best_from_grid(g6["rows"], B, 6)
        c5, r5 = climb(ev5, B, starts(ev5, B), max_steps=20)
        c6, r6 = climb(ev6, B, starts(ev6, B), max_steps=20)
        out["heuristic_gap"][str(B)] = {
            "exact5": ex5, "heuristic5": r5["num"] if r5 else None,
            "gap5": ex5 - r5["num"] if r5 else None,
            "exact6": ex6, "heuristic6": r6["num"] if r6 else None,
            "gap6": ex6 - r6["num"] if r6 else None,
            "cfg5": list(c5) if c5 else None,
            "cfg6": list(c6) if c6 else None,
            "exact5_cfg": d5, "exact6_cfg": d6}
    for size in sizes:
        pool = list(D.CANDIDATES_5) + extras[:size - 5]
        ev = Ev(db, pool)
        rec = {"pool_size": size, "pool": pool,
               "pool_cards": [{"cid": c, "name": P.name(c)} for c in pool],
               "budgets": {}}
        for B in BUDGETS:
            ex5, d5 = _best_from_grid(g5["rows"], B, 5)
            ex6, d6 = _best_from_grid(g6["rows"], B, 6)
            st = starts(ev, B, warm_cfgs=[d5, d6])
            cfg, r = climb(ev, B, st, max_steps=30)
            used_extra = [c for c in extras[:size - 5]
                          if cfg and cfg[ev.vars.index(c)] > 0]
            rec["budgets"][str(B)] = {
                "cfg": list(cfg), "vars": list(ev.vars),
                "cfg_dict": _cfg_dict(ev, cfg),
                "cards": D.spec_text(
                    {c: v for c, v in zip(ev.vars, cfg)
                     if c not in (D.EQUATION, D.MAGE)},
                    {D.EQUATION: cfg[-2], D.MAGE: cfg[-1]}),
                "r": r, "used_extra": used_extra,
                "delta_vs_exact5": r["num"] - ex5,
                "delta_vs_exact6": r["num"] - ex6,
                "n_classes": len(ev.classes)}
        out["pools"][str(size)] = rec
    out["wall_s"] = round(time.time() - t0, 2)
    if save:
        P.write_json("results_exp_e_expand.json", out)
    return out


def main():
    out = run()
    print("resource top", [(r["cid"], r["name"], r["spec"], r["tot"])
                           for r in out["resource_index"]["top"][:10]])
    print("heuristic_gap", out["heuristic_gap"])
    for s, rec in out["pools"].items():
        print("pool", s, [(c["cid"], c["name"]) for c in rec["pool_cards"]
                          [5:]])
        for B, br in rec["budgets"].items():
            print(" ", B, "num", br["r"]["num"],
                  "p", round(br["r"]["p"], 5),
                  "vs5", br["delta_vs_exact5"], "vs6",
                  br["delta_vs_exact6"], "extra", br["used_extra"],
                  "classes", br["n_classes"])
    print("wall", out["wall_s"])


if __name__ == "__main__":
    main()
