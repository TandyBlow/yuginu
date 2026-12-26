"""CLI: build a legal blank-pool deck around discovered tactics."""
import argparse
import json

from . import build_core as BC, discover as DC, paths as P


def build(pool="mixed_100", target=None, variant="primary", main_size=40,
          extra_limit=15, copy_limit=3, seed=259, verify=False, name=None,
          max_starts=24, max_plans=6, max_verify=24, time_limit=90.0,
          extra_max_verify=8, banned=(), fixed_counts=None, n_hands=200):
    cid = DC.resolve_card(target) if target is not None else None
    if target is not None and cid is None:
        return {"ok": False, "error": "target_not_found", "target": target}
    index = BC.load_index(pool)
    disc = BC.discover_pool(index, target=cid, seed=seed,
                            max_starts=max_starts, max_plans=max_plans,
                            max_verify=max_verify,
                            time_limit=time_limit,
                            extra_max_verify=extra_max_verify)
    out_name = name or ("%s_%s_%s" % (pool, variant,
                                       ("t%d" % cid) if cid else "free"))
    rec = BC.build_deck(index, disc["tactics"], out_name, variant=variant,
                        main_size=main_size, extra_limit=extra_limit,
                        max_copies=copy_limit, seed=seed, target=cid,
                        banned=banned, fixed_counts=fixed_counts,
                        verify_lines=True, n_hands=n_hands, write=True)
    if rec.get("ok"):
        rec["discovery_stats"] = disc["stats"]
        rec["n_tactics_discovered"] = len(disc["tactics"])
        P.write_json(P.DECKS / (out_name + ".json"),
                     {k: v for k, v in rec.items()
                      if k != "engine_traces"})
        P.write_json(P.DECKS / (out_name + "_traces.json"),
                     rec.get("engine_traces") or {})
    return rec


def main(argv=None):
    ap = argparse.ArgumentParser(description="R25.9 blank-pool deck builder")
    ap.add_argument("--pool", default="mixed_100")
    ap.add_argument("--target", default=None)
    ap.add_argument("--variant", default="primary")
    ap.add_argument("--main-size", type=int, default=40)
    ap.add_argument("--extra-limit", type=int, default=15)
    ap.add_argument("--copy-limit", type=int, default=3)
    ap.add_argument("--seed", type=int, default=259)
    ap.add_argument("--max-starts", type=int, default=24)
    ap.add_argument("--max-plans", type=int, default=6)
    ap.add_argument("--max-verify", type=int, default=24)
    ap.add_argument("--time-limit", type=float, default=90.0)
    ap.add_argument("--n-hands", type=int, default=200)
    ap.add_argument("--name", default=None)
    ap.add_argument("--verify", action="store_true")
    args = ap.parse_args(argv)
    P.utf8_stdio()
    rec = build(pool=args.pool, target=args.target, variant=args.variant,
                main_size=args.main_size, extra_limit=args.extra_limit,
                copy_limit=args.copy_limit, seed=args.seed,
                verify=args.verify, name=args.name,
                max_starts=args.max_starts, max_plans=args.max_plans,
                max_verify=args.max_verify, time_limit=args.time_limit,
                n_hands=args.n_hands)
    if not rec.get("ok"):
        print(json.dumps(rec, ensure_ascii=False, default=str))
        return 1
    brief = {"ok": True, "name": rec["name"], "pool": rec["pool"],
             "variant": rec["variant"],
             "main_size": len(rec["deck"]["main"]),
             "extra_size": len(rec["deck"]["extra"]),
             "core_tactics": rec["core_tactic_ids"],
             "metrics": {k: round(rec["metrics"][k], 4) for k in
                         ("p_combo", "p_one_card", "p_multi_line",
                          "p_brick", "p_utility", "p_dup_hopt")},
             "hand_classes": rec["hand_classes"]["counts"],
             "tactic_ok": [r["ok"] for r in rec["tactic_verification"]],
             "pair_ok": [r["ok"] for r in rec["pair_verification"]],
             "outputs": rec.get("outputs")}
    print(json.dumps(brief, ensure_ascii=False, indent=1, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
