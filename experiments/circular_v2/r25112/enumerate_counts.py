"""CLI: exact 256-vector probability enumeration from cached route groups."""
import argparse
import csv
import json
import time

from experiments.circular_v2.r25112 import constants as K
from experiments.circular_v2.r25112 import handspace as HS
from experiments.circular_v2.r25112 import library as LB
from experiments.circular_v2.r25112 import paths as P

MAIN_COLS = (
    "expand", "two_lvl6_fiends", "enter_requiem", "extra_summon_used",
    "caesar_2mat", "caesar_two_negates", "desirae_field",
    "desirae_equip_seq", "desirae_negate_two", "rextremende_immune",
    "disruption_any", "disruption_two_independent", "protection_any",
    "effective_terminal_any", "effective_terminal_normal_preserved",
    "effective_terminal_no_extra_hand_cost", "two_terminal_types",
    "no_effective_terminal", "normal_unused", "next_turn_resource")


def load_verified(mode, variant, tag="main", filler="A"):
    """Map hand_key -> list of {cap, deck_used, extra_used} verified."""
    p = P.OUT / "engine_verified_routes.json"
    if not p.exists():
        return {}
    doc = json.loads(p.read_text(encoding="utf-8"))
    key = "%s|%s|%s|%s" % (mode, variant, tag, filler)
    out = {}
    for hk, caps in (doc.get(key) or {}).items():
        rows = []
        for cap, rec in caps.items():
            if rec.get("ok"):
                rows.append({"cap": cap, "deck_used": rec.get("deck_used"),
                             "extra_used": rec.get("extra_used")})
        out[hk] = rows
    return out


def summarize(res):
    names = res["caps"]
    n = HS.N_X
    top = {}
    for c in MAIN_COLS:
        if c not in res["cap_idx"]:
            continue
        j = res["cap_idx"][c]
        col = res["P_model"][:, j]
        top[c] = {"max": float(col.max()), "min": float(col.min()),
                  "mean": float(col.mean()),
                  "argmax_vec": list(HS.VECTORS[int(col.argmax())])}
    return {
        "n_vectors": n, "n_hands": HS.N_HANDS, "n_caps": len(names),
        "variant": res["variant"], "n_groups": res["n_groups"],
        "caps": names,
        "mean_effective_terminal": float(
            res["P_model"][:, res["cap_idx"]["effective_terminal_any"]].mean())
        if "effective_terminal_any" in res["cap_idx"] else None,
        "top": top}


def save_arrays(res, name):
    P.write_json_compact(name, {
        "caps": res["caps"], "variant": res["variant"],
        "P_model": [[float(x) for x in row] for row in res["P_model"]],
        "P_verified": [[float(x) for x in row] for row in res["P_verified"]],
        "P_dead": [[float(x) for x in row] for row in res["P_dead"]]},
        out=P.CACHE)


def grid_rows(res, mode, variant):
    names = res["caps"]
    idx = res["cap_idx"]
    rows = []
    for xi, x in enumerate(HS.VECTORS):
        r = {"mode": mode, "extra": variant,
             "vector": "".join(str(v) for v in x),
             "a": x[0], "b": x[1], "c": x[2], "d": x[3],
             "slots": sum(x)}
        for c in MAIN_COLS:
            j = idx.get(c)
            r[c] = round(float(res["P_model"][xi, j]), 6) if j is not None \
                else 0.0
            r[c + "_verified"] = round(float(res["P_verified"][xi, j]), 6) \
                if j is not None else 0.0
        rows.append(r)
    return rows


def run(args=None):
    P.utf8_stdio()
    P.ensure()
    t0 = time.time()
    modes = ["strict", "cost_only"] if not args.mainmode else \
        [args.mode]
    variants = ["base", "loose"] if not args.variant else [args.variant]
    all_rows, summary = [], {}
    for mode in modes:
        hands = LB.load_hands(mode, args.tag, args.filler)
        for variant in variants:
            verified = load_verified(mode, variant, args.tag, args.filler)
            res = LB.evaluate(hands, variant=variant, verified=verified)
            key = "%s_%s" % (mode, variant)
            summary[key] = summarize(res)
            summary[key]["seconds"] = round(time.time() - t0, 2)
            save_arrays(res, "count_arrays_%s_%s.json" % (mode, variant))
            all_rows.extend(grid_rows(res, mode, variant))
            print("EVAL", key, summary[key]["mean_effective_terminal"],
                  round(time.time() - t0, 1), flush=True)
    with open(P.OUT / "FOUR_CARD_GRID.csv", "w", newline="",
              encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(all_rows[0].keys()))
        w.writeheader()
        w.writerows(all_rows)
    P.write_json("count_enumeration_summary.json", {
        "summary": summary, "seconds": round(time.time() - t0, 2),
        "validation": HS.verify_hand_space(),
        "definitions": {
            "effective_terminal_any": "caesar_2mat OR desirae_negate_two OR "
                                      "rextremende_immune",
            "no_effective_terminal": "complement within model-reachable "
                                     "routes for (X,H)",
            "P_model": "discovered virtual-route templates (upper model "
                       "reachability)",
            "P_verified": "routes with real-ocgcore evidence verified "
                          "(lower bound; monotone deck assumption)",
            "P_dead": "mass with hand solver EXHAUSTED_COMPLETE and no "
                      "feasible template reaching cap"}})
    print("DONE", round(time.time() - t0, 1))
    return summary


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="main")
    ap.add_argument("--filler", default="A")
    ap.add_argument("--mode", default="strict")
    ap.add_argument("--mainmode", action="store_true",
                    help="evaluate only --mode instead of both modes")
    ap.add_argument("--variant", default="")
    args = ap.parse_args(argv)
    run(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
