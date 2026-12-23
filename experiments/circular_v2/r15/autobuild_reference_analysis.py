"""Reference-table analysis helpers for R15 autobuild (copies/supports/synergy)."""
from collections import Counter

from .autobuild_core import POOL

TOL = 1e-9


def _single_deletions(deck):
    out = []
    seen = set()
    for i, card in enumerate(deck):
        base = list(deck)
        base.pop(i)
        for add in POOL:
            if base.count(add) >= 3:
                continue
            cand = tuple(sorted(base + [add]))
            if cand == deck or cand in seen:
                continue
            seen.add(cand)
            out.append((card, add, cand))
    return out


def _best_by_copies(rows):
    out = {}
    for card in POOL:
        wk = {}
        for k in range(4):
            vals = [r["W"] for r in rows if r["deck"].count(card) == k]
            if vals:
                wk[str(k)] = {"best_W": round(max(vals), 10),
                              "count": len(vals)}
        best_k = max((int(k) for k in wk),
                     key=lambda k: (wk[str(k)]["best_W"], -k))
        out[card] = {"by_copies": wk, "best_copies": best_k}
    return out


def _support_distinct(rows, limit=5):
    out = []
    seen = set()
    for r in rows:
        sup = tuple(sorted(set(r["deck"])))
        if sup in seen:
            continue
        seen.add(sup)
        out.append({"support": list(sup), "deck": r["deck"], "W": r["W"],
                    "distinct_cards": len(sup)})
        if len(out) >= limit:
            break
    return out


def _find_pair_witnesses(rows, exact_by_deck, limit=5):
    """Reference decks D where A alone and B alone lower W but A+B raises W."""
    out = []
    for row in rows:
        d = tuple(row["deck"])
        if "syn_a" in d or "syn_b" in d:
            continue
        w = row["W"]
        cards = sorted(set(d))
        for i, r1 in enumerate(cards):
            for r2 in cards[i:]:
                if r1 == r2 and d.count(r1) < 2:
                    continue
                def _rm(items):
                    c = Counter(d)
                    for r in items:
                        c[r] -= 1
                    c = Counter({k: v for k, v in c.items() if v})
                    return [x for x, n in c.items() for _ in range(n)]
                da = tuple(sorted(_rm([r1]) + ["syn_a"]))
                db = tuple(sorted(_rm([r2]) + ["syn_b"]))
                dab = tuple(sorted(_rm([r1, r2]) + ["syn_a", "syn_b"]))
                if max(Counter(dab).values()) > 3:
                    continue
                wa, wb, wab = (exact_by_deck.get(da), exact_by_deck.get(db),
                               exact_by_deck.get(dab))
                if wa is None or wb is None or wab is None:
                    continue
                if wa < w - TOL and wb < w - TOL and wab > w + TOL:
                    out.append({
                        "D": list(d), "W_D": w, "slots_replaced": [r1, r2],
                        "D_A": list(da), "W_A": wa,
                        "D_B": list(db), "W_B": wb,
                        "D_AB": list(dab), "W_AB": wab,
                        "interaction_I": round(wab - wa - wb + w, 10),
                    })
                    if len(out) >= limit:
                        return out
    return out


def _synergy_analysis(rows, exact_by_deck):
    best_pair = next((r for r in rows if "syn_a" in r["deck"] and
                      "syn_b" in r["deck"]), None)
    best_no_pair = next((r for r in rows if not ("syn_a" in r["deck"] and
                                                "syn_b" in r["deck"])), None)
    best_a_only = next((r for r in rows if "syn_a" in r["deck"] and
                        "syn_b" not in r["deck"]), None)
    best_b_only = next((r for r in rows if "syn_b" in r["deck"] and
                        "syn_a" not in r["deck"]), None)
    witness = None
    if best_pair is not None:
        deck = tuple(best_pair["deck"])
        w = best_pair["W"]
        repl = []
        for card, add, cand in _single_deletions(deck):
            if card in ("syn_a", "syn_b") and add not in ("syn_a", "syn_b"):
                cw = exact_by_deck.get(cand)
                if cw is not None:
                    repl.append({"removed": card, "added": add,
                                 "cand": list(cand), "W": cw,
                                 "delta": round(cw - w, 10)})
        witness = {
            "best_pair_deck": list(deck), "best_pair_W": w,
            "best_without_pair_W": best_no_pair["W"] if best_no_pair else None,
            "best_a_only_W": best_a_only["W"] if best_a_only else None,
            "best_b_only_W": best_b_only["W"] if best_b_only else None,
            "best_pair_outcomes": best_pair["outcomes"],
            "replace_one_syn_copy": sorted(repl, key=lambda x: -x["W"])[:10],
            "all_replacements_lower": bool(repl) and all(
                x["W"] < w - TOL for x in repl),
        }
    return {
        "top_deck_with_pair": witness,
        "strict_counterexamples_in_pool": _find_pair_witnesses(
            rows, exact_by_deck),
    }
