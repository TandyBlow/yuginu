"""Section 1-2: real deck audit and opening probability/sampling stats."""
from collections import Counter
from math import comb
from pathlib import Path
import sqlite3

from ..r4.openings import probability
from . import decks_audit, openings, specs

KEY_CARDS = (36521307, 88021907, 14558127, 23434538, 59438930, 94145021,
             97268402, 42141493, 59859086)


def card_names(root):
    db = sqlite3.connect(f"file:{root / 'cards.cdb'}?mode=ro", uri=True)
    try:
        return {r[0]: r[1] for r in db.execute("select id,name from texts")}
    finally:
        db.close()


def audit(root, engine=None, probe=True):
    kwargs = {"root": root, "probe": probe}
    if engine:
        kwargs["engine"] = engine
    out = decks_audit.audit_all(**kwargs)
    names = card_names(root)
    for row in out["decks"].values():
        for c in row["cards"]:
            c["name"] = names.get(c["code"], c["name"])
        if row.get("banlist"):
            for v in row["banlist"]["violations"]:
                v["name"] = names.get(v["code"], str(v["code"]))
    return out


def _deck_openings(name, deck, names):
    main = deck["main"]
    summary = openings.summarize(main)
    cards = {}
    for code in sorted(set(main)):
        cards[str(code)] = {
            "name": names.get(code, str(code)), "copies": main.count(code),
            "p_at_least_one": openings.p_at_least_one(main, code),
            "p_exactly": {str(k): openings.p_exactly(main, code, k)
                          for k in range(0, min(main.count(code), 5) + 1)},
            "p_duplicate": openings.p_duplicate_code(main, code),
        }
    top_dup = sorted(((c["p_duplicate"], k) for k, c in cards.items()),
                     reverse=True)[:8]
    return {
        "name": name, "summary": summary, "cards": cards,
        "top_duplicate_cards": [
            {"code": int(k), "name": cards[k]["name"], "p_duplicate": p}
            for p, k in top_dup if p > 0],
        "key_cards": {str(c): cards[str(c)] for c in KEY_CARDS if str(c) in cards},
    }


def _sample_check(name, deck, seed=20261222, n=20000):
    main = deck["main"]
    rows = openings.sample_openings(main, n, seed)
    out = {"name": name, "n": n, "seed": seed, "method": "PPS multiset sampling"}
    key = 36521307 if 36521307 in main else 14558127
    hits = [1 if key in r["hand"] else 0 for r in rows]
    est = openings.estimate_rate(rows, hits)
    out["p_at_least_one"] = {
        "code": key, "exact": openings.p_at_least_one(main, key), **est}
    dup = [1 if any(v >= 2 for v in Counter(r["hand"]).values()) else 0
           for r in rows]
    out["p_duplicate_any"] = {
        "exact": openings.p_duplicate_any(main), **openings.estimate_rate(rows, dup)}
    weights = Counter(r["weight"] for r in rows)
    out["multiset_weight_values"] = len(weights)
    out["distinct_sampled_hands"] = len({tuple(r["hand"]) for r in rows})
    out["max_share_of_single_multiset"] = max(weights.values()) / n
    return out


def _strat_check(deck, seed=777, n=2000):
    main = deck["main"]
    code = 36521307 if 36521307 in main else 14558127
    rows = openings.sample_openings(
        main, n, seed,
        strata={"key": "contains_key", "fn": lambda h: f"has_{code}" if code in h
                else f"no_{code}"})
    outcomes = [1 if code in r["hand"] else 0 for r in rows]
    return {"code": code, "n": n, "seed": seed,
            "method": "proportional stratified PPS (presence of one card)",
            "exact": openings.p_at_least_one(main, code),
            **openings.estimate_rate(rows, outcomes, stratified=True)}


def open_stats(root, names=None):
    root = Path(root)
    names = names or card_names(root)
    decks = specs.load_all(root)
    out = {"decks": {}, "copy_tables": {}, "sampling_checks": {}}
    for name, deck in decks.items():
        out["decks"][name] = _deck_openings(name, deck, names)
    for total in (40, 45):
        deck = [36521307] * 3 + [1] * (total - 3)
        out["copy_tables"][f"circle_3of{total}"] = openings.copy_probability_table(
            36521307, total_cards=total)
    for name in ("原神.ydk", "耀圣.ydk", "原神_45.ydk"):
        deck = decks[name]
        out["sampling_checks"][name] = _sample_check(name, deck)
        out["sampling_checks"][name + "_strat"] = _strat_check(deck)
    # verify all exact multiset weights reproduce physical probability mass
    for name in ("原神.ydk", "耀圣.ydk"):
        deck = decks[name]
        hands, weights, total = openings.distribution(deck["main"])
        out.setdefault("weight_checks", {})[name] = {
            "distinct_multisets": len(hands), "weight_sum": total,
            "physical_hands": comb(len(deck["main"]), 5),
            "first_prob_matches": round(
                weights[0] / total -
                probability(deck["main"], list(hands[0])), 12),
        }
    return out
