"""Opening categories A-G and budget-allocation strategies for discovery."""
import math
from collections import Counter

from ..r16 import decks
from ..r19 import coverage_match as CM

CATEGORIES = ("A", "B", "C", "D", "E", "F", "G")
STRATEGIES = ("uniform", "opening_prob", "uncovered_mass", "uncertainty",
              "new_cards_roles", "structural_diversity", "deck_eval_impact")


def tactic_refs(tactics):
    handmin, roles, all_codes = set(), set(), set()
    clauses = []
    for t in tactics:
        for cl in t.get("clauses") or [t]:
            hm = {int(k): int(v) for k, v in (cl.get("hand_min") or {}).items()}
            handmin |= set(hm)
            all_codes |= set(hm)
            el = set()
            for g in list(cl.get("hand_roles") or []) + list(
                    cl.get("generic_costs") or []):
                if g.get("any"):
                    continue
                el |= {int(x) for x in (g.get("eligible") or [])}
            roles |= el
            all_codes |= el
            clauses.append(hm)
    return {"handmin": handmin, "roles": roles, "all": all_codes,
            "clauses": clauses}


def hand_features(hand, deck_c, extra_c, tactics, refs=None):
    refs = refs or tactic_refs(tactics)
    hc = Counter(int(c) for c in hand)
    matched = any(CM.hand_clause_ok(dict(cl), hc, deck_c, extra_c)
                  for t in tactics for cl in (t.get("clauses") or [t]))
    partial = 0.0
    for hm in refs["clauses"]:
        tot = sum(hm.values())
        if tot:
            got = sum(min(hc.get(c, 0), n) for c, n in hm.items())
            partial = max(partial, got / tot)
    monsters = sum(n for c, n in hc.items()
                   if ((decks.card_data(c) or {}).get("type", 0) & 1))
    st = sum(n for c, n in hc.items()
             if ((decks.card_data(c) or {}).get("type", 0) & 6))
    any_hm = any(hc.get(c, 0) > 0 for c in refs["handmin"])
    any_role = any(hc.get(c, 0) > 0 for c in refs["roles"])
    novel = sum(n for c, n in hc.items() if c not in refs["all"])
    if matched:
        cat = "A"
    elif any_hm:
        cat = "B"
    elif any_role:
        cat = "C"
    elif monsters >= 3:
        cat = "D"
    elif st >= 3:
        cat = "E"
    elif len(hc) >= 4:
        cat = "F"
    else:
        cat = "G"
    return {"matched": matched, "category": cat, "partial": partial,
            "any_handmin": any_hm, "any_role": any_role,
            "novel_cards": novel, "distinct": len(hc),
            "monsters": monsters, "spell_trap": st}


def category_stats(pool):
    out = {}
    for cat in CATEGORIES:
        rows = [p for p in pool if p["features"]["category"] == cat]
        n = len(rows)
        if not n:
            out[cat] = {"n": 0, "p_matched": 0.0, "partial": 0.0,
                        "novel": 0.0, "uncertainty": 0.0}
            continue
        m = sum(1 for r in rows if r["features"]["matched"])
        ph = (m + 0.5) / (n + 1)
        unc = math.sqrt(ph * (1 - ph) / (n + 1))
        out[cat] = {
            "n": n, "p_matched": m / n,
            "partial": sum(r["features"]["partial"] for r in rows) / n,
            "novel": sum(r["features"]["novel_cards"] for r in rows) / (6 * n),
            "uncertainty": unc,
        }
    return out


def strategy_weights(stats, strategy):
    w = {}
    for cat in CATEGORIES:
        s = stats[cat]
        if s["n"] == 0:
            w[cat] = 0.0
            continue
        if strategy == "uniform":
            w[cat] = 1.0
        elif strategy == "opening_prob":
            w[cat] = s["n"]
        elif strategy == "uncovered_mass":
            w[cat] = s["n"] * (1.0 - s["p_matched"])
        elif strategy == "uncertainty":
            w[cat] = s["uncertainty"]
        elif strategy == "new_cards_roles":
            w[cat] = s["n"] * s["novel"]
        elif strategy == "structural_diversity":
            w[cat] = s["n"] * (1.0 - s["partial"]) * s["novel"]
        elif strategy == "deck_eval_impact":
            w[cat] = s["n"] * s["partial"]
        else:
            raise ValueError(strategy)
    tot = sum(w.values())
    if tot <= 0:
        return {c: 1.0 / len(CATEGORIES) for c in CATEGORIES}
    return {c: v / tot for c, v in w.items()}


def allocate(weights, n):
    raw = {c: weights[c] * n for c in CATEGORIES}
    base = {c: int(math.floor(raw[c])) for c in CATEGORIES}
    rem = n - sum(base.values())
    order = sorted(CATEGORIES, key=lambda c: (-(raw[c] - base[c]), c))
    for i in range(rem):
        base[order[i % len(order)]] += 1
    return base


def select_for_strategy(pool, strategy, n):
    stats = category_stats(pool)
    weights = strategy_weights(stats, strategy)
    alloc = allocate(weights, n)
    by_cat = {c: sorted([p for p in pool if
                         p["features"]["category"] == c],
                        key=lambda p: p["seed"]) for c in CATEGORIES}
    used, out = set(), []
    for cat in CATEGORIES:
        for p in by_cat[cat]:
            if alloc[cat] <= 0:
                break
            if p["seed"] in used:
                continue
            used.add(p["seed"])
            out.append({"seed": p["seed"], "category": cat})
            alloc[cat] -= 1
    left = n - len(out)
    if left > 0:
        for p in sorted(pool, key=lambda p: p["seed"]):
            if p["seed"] not in used:
                used.add(p["seed"])
                out.append({"seed": p["seed"],
                            "category": p["features"]["category"]})
                left -= 1
                if left <= 0:
                    break
    return {"strategy": strategy, "weights": weights, "allocated": alloc,
            "selected": out}
