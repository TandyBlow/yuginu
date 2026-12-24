"""CLI: hand analysis / exact vs sampled opening probabilities."""
import argparse
import json

from . import analyze_card as ACRD
from . import analyze_deck as ADK
from . import cache as CA
from . import decks as DK
from . import identity as ID
from . import paths
from . import probability as PR
from . import role_scan as RS
from . import roles as RL


def evaluate_hand(deck_name, deck, hand_cids, depth=4, budget=260,
                  choice_cap=4):
    roles = {}
    for cid in hand_cids:
        r = RL.analyze_card(int(cid), deck=deck, depth=depth,
                            budget=budget, choice_cap=choice_cap)
        roles[int(cid)] = r
    hand_ids = [int(c) for c in hand_cids]
    facts = []
    for cid in hand_ids:
        r = roles[cid]
        rn = list((r.get("roles") or {}).keys())
        static = RS.scan_card(cid, deck)
        hf = next((x for x in static.get("hand_cost_filters") or ()), None)
        partner = None
        if "starter_pseudo" in rn and hf:
            filt = hf.get("filter") or {}
            if hf.get("generic"):
                partner = next((o for o in hand_ids if o != cid), None)
            else:
                partner = next((o for o in hand_ids if o != cid and
                                ID.match_filter(ID.identity(o), filt)), None)
        facts.append({
            "card": cid, "name": ID.name(cid), "roles": {
                k: v.get("status") for k, v in (r.get("roles") or {}).items()},
            "starter_direct": "starter_direct" in rn,
            "starter_pseudo": "starter_pseudo" in rn,
            "starter_indirect": "starter_indirect" in rn,
            "starter_conditional": "starter_conditional" in rn,
            "pseudo_condition_satisfied": bool(partner),
            "pseudo_partner": partner,
            "extender_pre": "extender_pre" in rn,
            "extender_post": "extender_post" in rn,
            "brick_in_hand": "brick_in_hand" in rn,
            "requires_field": "extender_post" in rn and
                              "extender_pre" not in rn,
            "semantic_status": r.get("semantic_status"),
        })
    direct = [f["card"] for f in facts if f["starter_direct"]]
    valid_pseudo = [f["card"] for f in facts if f["starter_pseudo"] and
                    f["pseudo_condition_satisfied"]]
    extenders = [f["card"] for f in facts if f["extender_pre"]]
    pairs = []
    for a in hand_ids:
        for b in hand_ids:
            if a == b:
                continue
            fa = next(x for x in facts if x["card"] == a)
            fb = next(x for x in facts if x["card"] == b)
            if fa["starter_direct"] and fb["extender_pre"]:
                pairs.append({"starter": a, "extender": b,
                              "kind": "direct_starter+extender_pre"})
            if fa["starter_pseudo"] and fb["card"] == fa["pseudo_partner"]:
                pairs.append({"starter": a, "partner": b,
                              "kind": "pseudo_starter+hand_partner"})
    return {
        "deck": deck_name, "hand": hand_ids,
        "cards": facts,
        "summary": {
            "direct_starters": sorted(set(direct)),
            "valid_pseudo_starters": sorted(set(valid_pseudo)),
            "extenders_pre": sorted(set(extenders)),
            "compatible_pairs": pairs,
            "has_playable_starter": bool(direct or valid_pseudo),
            "brick_cards_in_hand": [f["card"] for f in facts
                                    if f["brick_in_hand"]],
            "note": "仅依据已建模语义；未知/未建模不等于无价值。",
        },
    }


def main(argv=None):
    ap = argparse.ArgumentParser(prog="analyze_hand")
    ap.add_argument("--deck")
    ap.add_argument("--ydk")
    ap.add_argument("--cards", nargs="*", default=[])
    ap.add_argument("--mode", choices=("exact", "sample", "both"),
                    default="exact")
    ap.add_argument("--hand-size", type=int, default=5)
    ap.add_argument("--samples", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=23)
    ap.add_argument("--depth", type=int, default=4)
    ap.add_argument("--budget", type=int, default=260)
    ap.add_argument("--choice-cap", type=int, default=4)
    ap.add_argument("--json-out")
    args = ap.parse_args(argv)
    deck_name, deck = ADK.load_any(args.deck, args.ydk)
    cards = sorted(set(deck.get("main") or []) | set(deck.get("extra") or []))
    roles_map = CA.compute_roles(deck_name, deck, cards, depth=args.depth,
                                 budget=args.budget, choice_cap=args.choice_cap)
    hsize = args.hand_size
    out = {"deck": deck_name}
    if args.mode in ("exact", "both"):
        out["exact"] = PR.exact_opening(deck, roles_map, hand_size=hsize)
    if args.mode in ("sample", "both"):
        out["sample"] = PR.sample_opening(deck, roles_map, hand_size=hsize,
                                          samples=args.samples, seed=args.seed)
    if "exact" in out and "sample" in out:
        out["exact_vs_sample"] = PR.compare_exact_sample(out["exact"],
                                                         out["sample"])
    if args.cards:
        cids = [ACRD.resolve_card(c) for c in args.cards]
        out["hand"] = evaluate_hand(deck_name, deck, cids, depth=args.depth,
                                    budget=args.budget,
                                    choice_cap=args.choice_cap)
    if args.json_out:
        paths.write_json(args.json_out, out)
    print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
    return out


if __name__ == "__main__":
    main()
