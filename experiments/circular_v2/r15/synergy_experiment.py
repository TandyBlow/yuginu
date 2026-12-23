"""R15 K: explicit pair/three-card synergy counterexample and search comparison."""
import itertools

from . import common
from .synergy_search import (BASE_D, CANDIDATES, HAND_SIZE, HORIZON, LP,
                             OPPONENT, _deck_replacing_big, _pair_methods, _w)


def _triple_extension():
    out = {}
    for c in ("syn_c", "pair_a", "draw2"):
        cards = ("syn_a", "syn_b", c)
        W = {}
        for r in range(4):
            for sub in itertools.combinations(cards, r):
                key = "".join({"syn_a": "A", "syn_b": "B",
                               "syn_c": "C", "pair_a": "C",
                               "draw2": "C"}[x] for x in sub) or "D"
                res = _w(_deck_replacing_big(list(sub)))
                W[key] = res["W"] if res else None
        I2 = None
        if None not in (W.get("A"), W.get("B"), W.get("AB"), W.get("D")):
            I2 = round(W["AB"] - W["A"] - W["B"] + W["D"], 10)
        I3 = None
        keys = ("ABC", "AB", "AC", "BC", "A", "B", "C", "D")
        if all(W.get(k) is not None for k in keys):
            I3 = round(W["ABC"] - W["AB"] - W["AC"] - W["BC"] +
                       W["A"] + W["B"] + W["C"] - W["D"], 10)
        out[c] = {"C_card": c, "W": W, "I_pair_AB": I2,
                  "I_three_way_inclusion_exclusion": I3}
    return out


def run(out_dir=None, verbose=True):
    out_dir = common.ensure_dir(out_dir or common.OUT_DIR)
    base = _w(BASE_D)
    w_base = base["W"]
    singles = {}
    for c in CANDIDATES:
        r = _w(_deck_replacing_big([c]))
        singles[c] = round(r["W"] - w_base, 10) if r else None
    pairs = list(itertools.combinations(CANDIDATES, 2))
    true_W, true_I, pair_rows = {}, {}, []
    for x, y in pairs:
        deck = _deck_replacing_big([x, y])
        r = _w(deck)
        if r is None:
            continue
        true_W[(x, y)] = r["W"]
        dA = _w(_deck_replacing_big([x]))
        dB = _w(_deck_replacing_big([y]))
        I = round(r["W"] - dA["W"] - dB["W"] + w_base, 10)
        true_I[(x, y)] = I
        pair_rows.append({
            "pair": [x, y], "deck": list(deck), "W": r["W"],
            "W_A": dA["W"], "W_B": dB["W"], "I": I,
            "single_A_delta": round(dA["W"] - w_base, 10),
            "single_B_delta": round(dB["W"] - w_base, 10),
        })
    valid_pairs = list(true_W)
    good = [p for p in valid_pairs if true_I[p] > 1e-9]
    best_pair = max(valid_pairs, key=lambda p: (true_W[p], p))
    methods, single_deltas, good_sorted, improving_sorted = _pair_methods(
        valid_pairs, true_I, true_W, w_base, true_W[best_pair])
    counterexample = {
        "D": list(BASE_D), "W_D": w_base,
        "replacement_slots": "two of the three 'big' copies",
        "common_reference_card": "big (two symmetric copies)",
        "A": "syn_a", "B": "syn_b",
        "D_A": list(_deck_replacing_big(["syn_a"])),
        "W_D_A": round(w_base + single_deltas["syn_a"], 10),
        "D_B": list(_deck_replacing_big(["syn_b"])),
        "W_D_B": round(w_base + single_deltas["syn_b"], 10),
        "D_AB": list(_deck_replacing_big(["syn_a", "syn_b"])),
        "W_D_AB": true_W[("syn_a", "syn_b")],
        "I_AB": true_I[("syn_a", "syn_b")],
        "condition_A_alone_lowers": single_deltas["syn_a"] < -1e-9,
        "condition_B_alone_lowers": single_deltas["syn_b"] < -1e-9,
        "condition_AB_alone_raises": (
            true_W[("syn_a", "syn_b")] > w_base + 1e-9),
    }
    out = {
        "schema": "r15_synergy_experiment_v1",
        "config": {"base_deck": list(BASE_D), "opponent": OPPONENT,
                   "hand_size": HAND_SIZE, "horizon": HORIZON, "lp": LP,
                   "candidate_cards": list(CANDIDATES),
                   "pair_decks_evaluated": len(pair_rows)},
        "counterexample": counterexample,
        "single_card_deltas": singles,
        "single_card_deltas_recomputed": single_deltas,
        "pairs": sorted(pair_rows, key=lambda r: (-r["I"], r["pair"])),
        "good_pairs_I_gt_0": [list(p) for p in good_sorted],
        "improving_pairs_W_gt_base": [list(p) for p in improving_sorted],
        "best_pair": {"pair": list(best_pair), "W": true_W[best_pair]},
        "search_comparison": methods,
        "triple_extension": _triple_extension(),
        "negative_single_not_excluded":
            "single_contribution_no_exclusion alternates high- and "
            "low-single-contribution pairs; syn_a/syn_b have negative "
            "single deltas but remain searchable.",
    }
    common.write_json(out_dir / "synergy_experiment.json", out)
    if verbose:
        print("counterexample:", counterexample)
        print("good pairs:", len(good), [list(p) for p in good_sorted])
        print("triple:", {k: v["I_three_way_inclusion_exclusion"]
                          for k, v in out["triple_extension"].items()})
    return out
