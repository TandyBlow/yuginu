"""Dead-card conditional contribution under modes A-E on exact hand states."""
import csv
import json
import math
import time
from collections import Counter
from pathlib import Path

from ..r8 import core
from ..r9 import probability
from . import deadcard_core as DC, discard, exchange_core as XC, identity, loader
from . import routes as R

OUT = Path(__file__).resolve().parent.parent / "r10_results" / "deadcard"
REOPT = Path(__file__).resolve().parent.parent / "r10_results" / "reoptimize" / "decks.json"
MODES = ("A", "B", "C", "D", "E")


def _load_decks():
    data = json.loads(REOPT.read_text(encoding="utf-8"))
    c = data["candidates"]
    return {n: {int(k): int(v) for k, v in c[n]["main_counts"].items()}
            for n in ("original", "program_r9", "expanded_full") if n in c}


def _zero():
    return Counter()


def analyze_deck(world, deck, extra, focus_codes):
    routes = R.routes_for_goal(world["routes"], world["goals"]["full"],
                               extra_codes=extra)
    comps = DC.compile_roles(routes)
    codes = sorted((discard._relevant_codes(routes, focus_codes) & set(deck)))
    denom = math.comb(sum(deck.values()), 5)
    states = list(probability.enumerate_hand_states(Counter(deck), codes))
    stats = {}
    for c in focus_codes:
        if deck.get(c, 0) <= 0:
            continue
        stats[c] = {
            "contains": 0, "base_contains": 0,
            "success": {m: 0 for m in MODES},
            "loss": {m: 0 for m in MODES},
            "d_all_loss": 0,
            "dup_w": 0, "dup_base": 0, "dup_d1_loss": 0, "dup_dall_loss": 0,
            "example": None, "example_weight": -1,
        }
    for hand, weight in states:
        remaining = {c: deck[c] - hand.get(c, 0) for c in deck
                     if deck[c] - hand.get(c, 0) > 0}
        base_ids = [i for i, comp in enumerate(comps)
                    if DC.route_ok(comp, hand, remaining)]
        base = bool(base_ids)
        for c, st in stats.items():
            hc = hand.get(c, 0)
            if hc <= 0:
                continue
            st["contains"] += weight
            if base:
                st["base_contains"] += weight
            for m in MODES:
                ok = DC.mode_ok(comps, base_ids, hand, remaining, c, m)
                if ok:
                    st["success"][m] += weight
                if base and not ok:
                    st["loss"][m] += weight
            if base and not DC.mode_all_removed_ok(
                    comps, base_ids, hand, remaining, c):
                st["d_all_loss"] += weight
            if hc >= 2:
                st["dup_w"] += weight
                if base:
                    st["dup_base"] += weight
                    if not DC.mode_ok(comps, base_ids, hand, remaining,
                                      c, "D"):
                        st["dup_d1_loss"] += weight
                    if not DC.mode_all_removed_ok(
                            comps, base_ids, hand, remaining, c):
                        st["dup_dall_loss"] += weight
            if weight > st["example_weight"]:
                st["example_weight"] = weight
                st["example"] = {str(k): int(v) for k, v in sorted(hand.items())}
    out = {}
    for c, st in stats.items():
        contains = st["contains"]
        base_c = st["base_contains"]
        rec = {
            "code": int(c), "name": identity.db_name(c),
            "label": identity.alias_for(c),
            "hands_with_card_prob": round(contains / denom, 8),
            "base_cov_given_card": round(base_c / max(1, contains), 8),
            "modes": {},
            "duplicate": {
                "hands_with_2plus_prob": round(st["dup_w"] / denom, 8),
                "base_cov_given_2plus": round(
                    st["dup_base"] / max(1, st["dup_w"]), 8),
                "remove_one_loss_cond_2plus": round(
                    st["dup_d1_loss"] / max(1, st["dup_w"]), 8),
                "remove_all_loss_cond_2plus": round(
                    st["dup_dall_loss"] / max(1, st["dup_w"]), 8),
            },
            "example_hand": st["example"],
        }
        for m in MODES:
            rec["modes"][m] = {
                "success_prob_all_hands": round(st["success"][m] / denom, 8),
                "loss_prob_all_hands": round(st["loss"][m] / denom, 8),
                "loss_cond_card": round(st["loss"][m] / max(1, contains), 8),
                "loss_cond_base_card": round(
                    st["loss"][m] / max(1, base_c), 8),
            }
        rec["remove_all_copies_loss_cond_card"] = round(
            st["d_all_loss"] / max(1, contains), 8)
        rec["remove_all_copies_loss_prob_all"] = round(
            st["d_all_loss"] / denom, 8)
        rec["generic_cost_placeholder_value"] = round(
            (st["loss"]["D"] - st["loss"]["E"]) / max(1, contains), 8)
        out[str(c)] = rec
    return out, len(states)


def run(out_dir=None):
    out_dir = Path(out_dir or OUT)
    out_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    w = loader.load_world(apply_semantics=True, include_r10=True)
    decks = _load_decks()
    focus = list(XC.FOCUS_CODES)
    result = {"schema": "r10_deadcard_v1", "decks": {}}
    for name, deck in decks.items():
        t1 = time.perf_counter()
        extra = w["original_extra"] if name == "original" else w["extra"]
        stats, nstates = analyze_deck(w, deck, extra, focus)
        result["decks"][name] = {
            "hand_states": nstates,
            "elapsed_sec": round(time.perf_counter() - t1, 3),
            "cards": stats,
        }
    rows = []
    for name, block in result["decks"].items():
        for c, r in block["cards"].items():
            row = {"deck": name, "code": c, "label": r["label"],
                   "name": r["name"],
                   "hands_with_card_prob": r["hands_with_card_prob"],
                   "base_cov_given_card": r["base_cov_given_card"],
                   "remove_all_copies_loss_cond_card":
                       r["remove_all_copies_loss_cond_card"],
                   "generic_cost_placeholder_value":
                       r["generic_cost_placeholder_value"]}
            for m in MODES:
                row[f"loss_{m}_cond_card"] = r["modes"][m]["loss_cond_card"]
                row[f"loss_{m}_prob_all"] = r["modes"][m]["loss_prob_all_hands"]
            row.update({f"dup_{k}": v for k, v in r["duplicate"].items()})
            rows.append(row)
    fields = list(rows[0].keys()) if rows else []
    with (out_dir / "deadcard_summary.csv").open("w", encoding="utf-8", newline="") as f:
        wtr = csv.DictWriter(f, fieldnames=fields)
        wtr.writeheader()
        for row in rows:
            wtr.writerow(row)
    result["elapsed_sec"] = round(time.perf_counter() - t0, 3)
    path = out_dir / "deadcard.json"
    path.write_text(json.dumps(result, ensure_ascii=False, indent=1),
                    encoding="utf-8")
    return result, path


if __name__ == "__main__":
    r, p = run()
    print(json.dumps({"path": str(p), "elapsed": r["elapsed_sec"]}))
