"""CLI: solve one concrete five-card hand with real-engine verification."""
import argparse
import json

from experiments.circular_v2.r25102 import decks as DK
from experiments.circular_v2.r25102 import engine_hand as EH
from experiments.circular_v2.r25102 import experiment_util as EU
from experiments.circular_v2.r25102 import hand_search as HS
from experiments.circular_v2.r25102 import paths as P


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--deck", default="", help="ydk name/path or component")
    ap.add_argument("--hand", default="", help="comma separated card ids")
    ap.add_argument("--budget", "--expansions", dest="expansions",
                    type=int, default=800)
    ap.add_argument("--time-limit", type=float, default=20.0)
    ap.add_argument("--max-depth", type=int, default=12)
    ap.add_argument("--route-cap", type=int, default=4)
    ap.add_argument("--no-extra", action="store_true")
    ap.add_argument("--allow-extra", action="store_true")
    ap.add_argument("--inert", default="", help="comma ids treated inert")
    ap.add_argument("--inert-mode", default="strict")
    ap.add_argument("--engine-verify", action="store_true")
    ap.add_argument("--out", default="")
    args = ap.parse_args(argv)
    P.utf8_stdio()
    P.ensure()
    pool = DK.fresh_pool()
    if args.deck in ("", "component"):
        deck, fillers = EU.component_deck(extra_copies=2, counts=3)
        if not args.hand:
            args.hand = ",".join(str(c) for c in
                                 [98567237, 96576187, 97651498,
                                  fillers[0], fillers[1]])
            args.inert = ",".join(str(c) for c in fillers[:2])
    else:
        deck = DK.load_ydk(args.deck)
        deck["fillers"] = []
    hand = [int(x) for x in args.hand.split(",") if x.strip()]
    check = DK.validate_hand(deck, hand)
    if not check.get("ok"):
        print(json.dumps({"error": "invalid_hand", "check": check},
                         ensure_ascii=False))
        return 2
    inert = [int(x) for x in args.inert.split(",") if x.strip()]
    opts = {}
    if inert:
        opts["inert_cids"] = inert
        opts["inert_mode"] = args.inert_mode
    if args.no_extra:
        opts["allow_extra"] = False
    elif args.allow_extra:
        opts["allow_extra"] = True
    res = HS.solve_hand(
        pool, deck, hand, opts=opts, max_depth=args.max_depth,
        max_expansions=args.expansions, time_limit=args.time_limit,
        max_states=4000, route_cap=args.route_cap,
        experiment="CLI:solve_hand", compute_capabilities="routes")
    out = {
        "deck_id": DK.deck_id(deck), "hand": hand,
        "status": res.get("status"), "stats": res.get("stats"),
        "n_states": res.get("n_states"),
        "quick_capability_union": res.get("quick_capability_union"),
        "best_units": res.get("best_units"),
        "aggregate": {k: (res.get("aggregate") or {}).get(k) for k in (
            "ever_used", "hand_cards_used", "hand_cards_never_used",
            "normal_unused_states", "first_steps")},
        "routes": [EU.compact_route(r) for r in res.get("routes") or []],
        "engine": None}
    if args.engine_verify:
        r = res.get("routes") or [None]
        if r and r[0]:
            ev = EH.verify_route(deck, hand, r[0])
            ch = ev.get("chosen") or {}
            out["engine"] = {
                "ok": ev.get("ok"), "executed": ch.get("executed"),
                "checks_all": ch.get("checks_all"),
                "zones_match_model": ch.get("zones_match_model"),
                "zone_diffs": ch.get("zone_diffs"),
                "mismatch": ch.get("mismatch"),
                "zones_engine": ch.get("zones_engine")}
    if args.out:
        P.write_json(args.out, out)
    print(json.dumps({
        "deck_id": out["deck_id"], "hand": hand,
        "status": out["status"], "n_states": out["n_states"],
        "routes": len(out["routes"]),
        "tags": len(out["quick_capability_union"] or []),
        "engine_ok": (out["engine"] or {}).get("ok")}, ensure_ascii=False))
    if not args.out:
        print(json.dumps(out, ensure_ascii=False)[:4000])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
