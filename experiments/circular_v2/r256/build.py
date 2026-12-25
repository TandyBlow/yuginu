"""CLI: build a legal deck from an empty deck using verified tactics."""
import argparse
import json

from . import pipeline as PL


def main(argv=None):
    ap = argparse.ArgumentParser(description="R25.6 autonomous deck builder")
    ap.add_argument("--pool", required=True)
    ap.add_argument("--main-size", type=int, default=40)
    ap.add_argument("--extra-limit", type=int, default=15)
    ap.add_argument("--copy-limit", type=int, default=3)
    ap.add_argument("--banlist", default=None,
                    help="local lflist section, e.g. 2026.1")
    ap.add_argument("--target", type=int, default=None)
    ap.add_argument("--granted-by", type=int, default=None)
    ap.add_argument("--theme", default=None)
    ap.add_argument("--around-card", type=int, default=None)
    ap.add_argument("--card", type=int, default=None)
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--n-hands", type=int, default=200)
    ap.add_argument("--seed", type=int, default=256)
    ap.add_argument("--max-evals", type=int, default=140)
    ap.add_argument("--name", default=None)
    ap.add_argument("--no-counterfactual", action="store_true")
    args = ap.parse_args(argv)
    if args.target is not None or args.granted_by is not None:
        mode = "target"
    elif args.theme:
        mode = "theme"
    elif args.around_card is not None or args.card is not None:
        mode = "card"
    else:
        mode = "free"
    around = args.around_card if args.around_card is not None else args.card
    rec = PL.build(
        args.pool, mode=mode, target=args.target, granted=args.granted_by,
        theme=args.theme, around_card=around, copy_limit=args.copy_limit,
        use_banlist=bool(args.banlist), main_size=args.main_size,
        extra_limit=args.extra_limit, seed=args.seed,
        max_evals=args.max_evals, verify=args.verify, n_hands=args.n_hands,
        name=args.name, counterfactual=not args.no_counterfactual)
    if not rec.get("ok"):
        print(json.dumps(rec, ensure_ascii=False))
        return 1
    out = {
        "ok": True, "name": rec["name"], "outputs": rec["outputs"],
        "main_counts": rec["main_counts"],
        "extra_counts": rec["extra_counts"],
        "groups": rec["groups"],
        "A_prob_any_startup": rec["metrics"]["A"]["prob_any_startup"],
        "D_prob_handtrap": rec["metrics"]["D"]["prob_at_least_one"],
        "target_group": rec["metrics"].get("groups", {}),
        "n_evaluated": rec["n_evaluated"],
        "elapsed_s": rec["elapsed_s"],
    }
    if args.verify:
        v = rec.get("verification") or {}
        out["verification"] = {
            "n_hands": v.get("n_hands"),
            "static_coverage_rate": (v.get("sampled") or {}).get(
                "static_coverage_rate"),
            "engine_ok": (v.get("sampled") or {}).get("n_engine_ok"),
            "engine_fail": (v.get("sampled") or {}).get("n_engine_fail"),
            "uncovered": (v.get("sampled") or {}).get("n_uncovered"),
            "false_negatives": v.get("false_negative_count"),
        }
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
