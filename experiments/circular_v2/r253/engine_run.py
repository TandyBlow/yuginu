"""Paired natural-hand engine validation, categories A-F and stats."""
from collections import Counter

from . import common as CM
from . import deck as D
from . import engine_cats as CC
from . import engine_eval as EV
from . import engine_natural as EN
from . import paths as P
from . import sweep as SW
from . import tactic as T

SEEDS = {"calibration": 25301, "final_validation": 25399}


def _exact(runner, db, decks):
    out = {}
    for de in decks:
        if de["name"] == "base_original":
            cnt = Counter(int(c) for c in de["deck"]["main"])
            cls = sorted(cnt)
            sw = SW.Sweep(db["tactics"], cls, extra_c={D.TARGET: 1})
            ev = sw.evaluate([cnt[c] for c in cls])
            out[de["name"]] = {"num": ev["numerator"],
                               "den": ev["denominator"]}
            continue
        cfg = de["cfg"]
        nx = 6 if len(cfg) == 8 else 5
        g = P.read_json(P.ensure() / ("grid6.json" if nx == 6
                                      else "grid5.json"))
        row = next(r for r in g["rows"]
                   if [r[f"x{i}"] for i in range(nx)] == cfg[:nx] and
                   [r["s_eq"], r["s_m"]] == cfg[nx:])
        out[de["name"]] = {"num": int(row["numerator"]),
                           "den": int(row["denominator"])}
    return out


def categories(runner, db, decks):
    out = {"A_known_success": [], "C_uncovered": [],
           "E_duplicate": [], "F_support": [], "B_deck_exhausted": None}
    for de in decks:
        name, deck = de["name"], de["deck"]
        cnt = Counter(int(c) for c in deck["main"])
        ex = Counter(int(c) for c in deck["extra"])
        hand, tid = CC.known_success(db, deck)
        for cat, fn in (("A_known_success", lambda h=hand: h),
                        ("C_uncovered", lambda d=deck: CC.uncovered(d)),
                        ("E_duplicate", lambda d=deck: CC.duplicate_hand(d)),
                        ("F_support", lambda d=deck: CC.support_hand(d))):
            h = fn()
            if h is None:
                out[cat].append({"deck": name, "hand": None,
                                 "available": False})
                continue
            r = runner.eval_hand(db, name, deck, cnt, ex, h, engine=True,
                                 fallback=(cat != "C_uncovered"))
            out[cat].append({"deck": name, "hand": h, "available": True,
                             "ref_tactic": tid if cat == "A_known_success"
                             else None,
                             "model_status": r["model_status"],
                             "positive": r["positive"],
                             "engine_ok": r["engine_ok"],
                             "tactic_id": r["tactic_id"],
                             "mismatch": r["mismatch"],
                             "replan_ok": (r.get("replan") or {}).get("ok"),
                             "unknown": r["unknown"]})
    sp = CC.special_exhausted()
    deck, hand = sp["deck"], sp["hand"]
    cnt = Counter(int(c) for c in deck["main"])
    ex = Counter(int(c) for c in deck["extra"])
    pat, miss, reasons = 0, 0, []
    for t in db["tactics"]:
        r = T.feasible(t, cnt, hand, extra=ex)
        kinds = {x.get("kind") for x in (r.get("reasons") or [])}
        if r["status"] in (T.SATISFIED, T.SATISFIED_ASSUMED):
            pat += 1
        elif "deck_missing" in kinds and "hand_missing" not in kinds:
            pat += 1
            miss += 1
            reasons.append({"tactic_id": t["id"],
                            "reasons": r["reasons"]})
    rep = runner.solver_replan(deck, hand, max_solutions=8, budget=50000)
    out["B_deck_exhausted"] = {
        "cfg": sp["cfg"], "hand": hand, "pattern_tactics": pat,
        "deck_missing_tactics": miss, "examples": reasons[:5],
        "model_status": "negative" if pat == 0 else "deck_missing",
        "solver_search": rep}
    return out


def main():
    db_full = CM.load_db()
    db_v0 = P.read_json(P.ensure() / "tactics_db_v0.json")
    db_iter = P.read_json(P.ensure() / "tactics_db_iter_final.json")
    runner = EV.Runner(db_full, db_v0, db_iter)
    decks = CC.build_rep_decks()
    exact = _exact(runner, db_full, decks)
    all_rows, all_samples, seed_recs = [], [], {}
    for label, seed in SEEDS.items():
        rows, samples = EN.run_seed(
            runner, decks, seed, n=100,
            solver_sample=2 if label == "calibration" else 0)
        all_rows.extend(rows)
        all_samples.extend(samples)
        seed_recs[label] = {
            "seed": seed, "n_per_deck": 100,
            "summary": EN.summarize(rows, exact),
            "solver_samples": samples}
        print("seed", label, seed, "rows", len(rows), flush=True)
    cats = categories(runner, db_full, decks)
    res = {"schema": "r253_engine_eval_v1",
           "frozen_versions": {
               "full31": db_full["version"], "v0": db_v0["version"],
               "iter24": db_iter["version"]},
           "seeds": seed_recs, "categories": cats,
           "engine_calls": runner.engine_calls,
           "pairing_note": (
               "for each seed, 100 index tuples sampled from range(40) "
               "without replacement define canonical sorted main-deck "
               "positions; the same tuples are applied to every deck so "
               "hand index t pairs identical physical slot indices across "
               "decks and DB variants"),
           "scope_note": ("natural hands are uniform 5-card subsets of "
                          "each 40-card main deck; engine replay uses the "
                          "real r252 verify_plan G1/G2/G3/probe on a fresh "
                          "engine per hand; model-negative hands are not "
                          "exhaustively proven impossible")}
    P.write_json("results_engine_eval.json", res)
    fields = ["deck", "seed", "hand_idx", "hand", "model_status",
              "positive", "unknown_count", "h_any", "tactic_id",
              "engine_ok", "g1", "g2", "g3", "survived", "mismatch",
              "v0_pos", "v0_engine_ok", "iter_pos"]
    P.write_csv("engine_natural.csv", all_rows, fields)
    return res


if __name__ == "__main__":
    r = main()
    for label, rec in r["seeds"].items():
        print("==", label)
        for name, s in rec["summary"].items():
            print(name, "n", s["n"], "model+", s["model_positive"],
                  "engine_ok", s["engine_success"],
                  "rate", round(s["engine_success"] / s["n"], 3),
                  "exact", round(s["exact_prob"] or 0, 3))
    print("cats", {k: (len(v) if isinstance(v, list) else
                       {kk: v[kk] for kk in ("pattern_tactics",
                                             "deck_missing_tactics")})
                   for k, v in r["categories"].items()})
    print("engine_calls", r["engine_calls"])
