"""CLI: exact copy-count optimization and optional engine verification."""
import argparse
import itertools
import json
from collections import Counter
from pathlib import Path

from . import common as CM
from . import deck as D
from . import paths as P
from . import sweep as SW
from .optimize_io import verify, write_counts, write_ydk


def _goal(args):
    return {"target": int(args.target), "goal_level": "G3",
            "granted_by": int(args.granted_by),
            "material_card": int(args.granted_by)}


def _parse_fixed(s):
    if not s:
        return {}
    out = {}
    for part in s.split(","):
        k, v = part.split(":")
        out[int(k)] = int(v)
    return out


def optimize(db, cand, fixed_sup, limit, budget, extra_c):
    sup_cids = list(fixed_sup) if fixed_sup else [D.EQUATION, D.MAGE]
    classes = []
    for c in list(cand) + sup_cids + [D.FILLER_PROXY]:
        if int(c) not in classes:
            classes.append(int(c))
    sw = SW.Sweep(db["tactics"], classes, extra_c=extra_c)
    x_iter = itertools.product(range(limit + 1), repeat=len(cand))
    if fixed_sup:
        s_iter = [tuple(fixed_sup[c] for c in sup_cids)]
    else:
        s_iter = list(itertools.product(range(limit + 1),
                                        repeat=len(sup_cids)))
    best = None
    ties = 0
    n_eval = 0
    for x in x_iter:
        for s in s_iter:
            slots = sum(x) + sum(s)
            if slots > budget or slots > 40:
                continue
            n_eval += 1
            xd = {c: x[i] for i, c in enumerate(cand)}
            sup = {c: s[i] for i, c in enumerate(sup_cids)}
            vec = D.deck_class_vector(xd, sup, classes,
                                      filler_cid=D.FILLER_PROXY)
            r = sw.evaluate(vec)
            key = (r["numerator"], -slots, tuple(-v for v in x),
                   tuple(-v for v in s))
            if best is None or key > best["key"]:
                best = {"numerator": r["numerator"],
                        "denominator": r["denominator"],
                        "probability": r["probability"],
                        "x": dict(xd), "sup": dict(sup), "slots": slots,
                        "failure_breakdown": r["failure_breakdown"],
                        "overlap_weight": r["overlap_weight"],
                        "n_active_tactics": r["n_active_tactics"],
                        "x_tuple": tuple(x), "s_tuple": tuple(s), "key": key}
                ties = 1
            elif key[:2] == best["key"][:2]:
                ties += 1
    if best is None:
        raise SystemExit("no feasible configuration under budget")
    best["tie_count_same_num_slots"] = ties
    best["n_configs_evaluated"] = n_eval
    return best


def main(argv=None):
    ap = argparse.ArgumentParser(description="R25.3 exact copy optimizer")
    ap.add_argument("--deck", default=None,
                    help="YDK used for extra deck and filler base")
    ap.add_argument("--target", type=int, default=D.TARGET)
    ap.add_argument("--granted-by", type=int, default=D.GRANT)
    ap.add_argument("--candidates", default=",".join(
        str(c) for c in D.CANDIDATES_5))
    ap.add_argument("--fixed-supports", default="",
                    help="cid:n,... fixed support copies (count in budget)")
    ap.add_argument("--main-budget", type=int, default=12)
    ap.add_argument("--extra-budget", type=int, default=1)
    ap.add_argument("--copy-limit", type=int, default=3)
    ap.add_argument("--db", default="tactics_db.json")
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--export-ydk", default=None)
    ap.add_argument("--export-counts", default=None)
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)
    db = CM.load_db(args.db)
    goal = _goal(args)
    bg = db["goal"]
    if int(bg.get("target")) != goal["target"] or \
            int(bg.get("granted_by")) != goal["granted_by"]:
        raise SystemExit("tactics DB goal differs from target/granted-by")
    cand = [int(c) for c in args.candidates.split(",") if c.strip()]
    fixed_sup = _parse_fixed(args.fixed_supports)
    base = P.read_ydk(args.deck) if args.deck else D.load_base_deck()
    extra = list(base["extra"])
    extra_c = Counter({D.TARGET: 1}) if args.extra_budget >= 1 else Counter()
    best = optimize(db, cand, fixed_sup, args.copy_limit,
                    min(args.main_budget, 40), extra_c)
    xd, sup = best["x"], best["sup"]
    deck = D.build_deck(xd, sup, limit=args.copy_limit, extra=extra)
    out = {
        "schema": "r253_optimize_v1", "db_version": db["version"],
        "goal": goal, "main_budget": args.main_budget,
        "extra_budget": args.extra_budget, "copy_limit": args.copy_limit,
        "fixed_supports": {str(k): v for k, v in fixed_sup.items()},
        "candidates": cand,
        "n_configs_evaluated": best["n_configs_evaluated"],
        "selected": [{"cid": c, "name": P.name(c), "copies": n,
                      "zone": "candidate"} for c, n in sorted(xd.items())
                     if n] +
        [{"cid": c, "name": P.name(c), "copies": n, "zone": "support"}
         for c, n in sorted(sup.items()) if n],
        "main_slots": best["slots"],
        "extra_slots_used": 1 if args.extra_budget >= 1 else 0,
        "filler_copies": 40 - best["slots"],
        "numerator": best["numerator"],
        "denominator": best["denominator"],
        "probability": best["probability"],
        "pattern_numerator": best["numerator"] +
        best["failure_breakdown"].get("hand_satisfied_deck_missing", 0),
        "failure_breakdown": best["failure_breakdown"],
        "overlap_weight": best["overlap_weight"],
        "n_active_tactics": best["n_active_tactics"],
        "tie_count_same_num_slots": best["tie_count_same_num_slots"]}
    if args.verify:
        out["verify"] = verify(db, deck, goal)
    if args.export_ydk:
        write_ydk(args.export_ydk, deck)
    if args.export_counts:
        write_counts(args.export_counts, deck, xd, sup)
    if args.out:
        Path(args.out).write_text(json.dumps(out, ensure_ascii=False,
                                             indent=1), encoding="utf-8")
    print(json.dumps({k: out[k] for k in (
        "selected", "main_slots", "numerator", "denominator",
        "probability", "tie_count_same_num_slots")}, ensure_ascii=False))
    if args.verify:
        print("verify", out["verify"]["n_active"], out["verify"]["n_verified"])
    if args.export_ydk:
        print("wrote", args.export_ydk)
    if args.export_counts:
        print("wrote", args.export_counts)
    return out


if __name__ == "__main__":
    main()
