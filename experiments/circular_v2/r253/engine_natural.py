"""Paired natural-hand sampling and statistical summaries."""
from collections import Counter

from . import engine_cats as CC
from . import engine_stats as ES
from . import tactic as T

PAIRED_ENGINE = {"base_original", "med_12", "max_21", "addon_12"}


def run_seed(runner, decks, seed, n=100, solver_sample=0):
    idxs = CC.sample_idx(seed, n)
    rows, samples = [], []
    for de in decks:
        name = de["name"]
        deck = de["deck"]
        cnt = Counter(int(c) for c in deck["main"])
        ex = Counter(int(c) for c in deck["extra"])
        hands = CC.natural_hands(deck, idxs)
        neg_hands = []
        for hi, hand in enumerate(hands):
            r = runner.eval_hand(runner.db_full, name, deck, cnt, ex, hand,
                                 engine=True, fallback=True)
            row = {"deck": name, "seed": seed, "hand_idx": hi,
                   "hand": hand, "positive": r["positive"],
                   "model_status": r["model_status"],
                   "unknown_count": r["unknown"], "h_any": r["h_any"],
                   "tactic_id": r["tactic_id"], "engine_ok": r["engine_ok"],
                   "g1": r["g1"], "g2": r["g2"], "g3": r["g3"],
                   "survived": r["survived"], "mismatch": r["mismatch"],
                   "error": r["error"], "tried": r["tried"],
                   "replan": r["replan"]}
            if runner.db_v0 is not None:
                app_v0 = runner.model(runner.db_v0, cnt, ex, hand)[0]
                row["v0_pos"] = bool(app_v0)
                if name in PAIRED_ENGINE and app_v0:
                    rv = runner.eval_hand(runner.db_v0, name, deck, cnt, ex,
                                          hand, engine=True, fallback=False)
                    row["v0_engine_ok"] = rv["engine_ok"]
                else:
                    row["v0_engine_ok"] = None
            if runner.db_iter is not None:
                row["iter_pos"] = bool(runner.model(runner.db_iter, cnt, ex,
                                                    hand)[0])
            rows.append(row)
            if not r["positive"] and len(neg_hands) < solver_sample:
                neg_hands.append((hi, hand))
        for hi, hand in neg_hands:
            rep = runner.solver_replan(deck, hand, max_solutions=8,
                                       budget=50000)
            samples.append({"deck": name, "seed": seed, "hand_idx": hi,
                            "hand": hand, "search": rep})
    return rows, samples


def summarize(rows, exact):
    out = {}
    for name in sorted({r["deck"] for r in rows}):
        rs = [r for r in rows if r["deck"] == name]
        n = len(rs)
        pos = [r for r in rs if r["positive"]]
        eng = sum(1 for r in rs if r["engine_ok"])
        eng_unk = sum(1 for r in rs if r["error"] and not r["engine_ok"])
        m_unk = sum(1 for r in rs if r["model_status"] == "unknown")
        replan = sum(1 for r in rs if (r.get("replan") or {}).get("ok"))
        rec = {
            "n": n, "model_positive": len(pos),
            "model_negative": sum(1 for r in rs
                                  if r["model_status"] == "negative"),
            "model_unknown": m_unk, "h_pattern_any": sum(1 for r in rs
                                                         if r["h_any"]),
            "engine_success": eng, "engine_fail": len(pos) - eng,
            "engine_unknown": eng_unk, "replan_ok": replan,
            "model_positive_rate": ES.wilson_counts(len(pos), n),
            "engine_success_rate": ES.wilson_counts(eng, n),
            "bounds": {"lower": eng / n if n else 0.0,
                       "upper": (eng + m_unk + eng_unk) / n if n else 0.0},
            "exact": exact.get(name),
            "exact_prob": (exact[name]["num"] / exact[name]["den"]
                           if name in exact else None),
            "engine_success_given_positive": (
                ES.wilson_counts(eng, len(pos)) if pos else None),
            "mismatches": [r["mismatch"] for r in pos
                           if not r["engine_ok"]][:10]}
        if any("v0_pos" in r for r in rs):
            rec["paired_model_full_vs_v0"] = ES.paired(
                [int(r.get("v0_pos", False)) for r in rs],
                [int(r["positive"]) for r in rs])
        if any("iter_pos" in r for r in rs):
            rec["paired_model_full_vs_iter"] = ES.paired(
                [int(r.get("iter_pos", False)) for r in rs],
                [int(r["positive"]) for r in rs])
        v0e = [r.get("v0_engine_ok") for r in rs]
        if any(x is not None for x in v0e):
            rec["paired_engine_full_vs_v0"] = ES.paired(
                [int(bool(x)) for x in v0e],
                [int(bool(r["engine_ok"])) for r in rs])
        out[name] = rec
    return out
