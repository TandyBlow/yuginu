"""I: derive automatic deck constraints from discovered routes and probe probability."""
import json
from collections import Counter, defaultdict

from . import common
from ..r9 import probability as P

EXTRA_BITS = 0x40 | 0x2000 | 0x800000 | 0x4000000


def _meta(cid):
    return common.card_meta(int(cid))


def _is_extra(cid):
    return bool((_meta(cid).get("type") or 0) & EXTRA_BITS)


def constraint_from_route(route, target_card_id):
    hand = Counter()
    generic = []
    for hc in (route.get("metrics") or {}).get("hand_cards") or ():
        if isinstance(hc, int):
            hand[hc] += 1
        else:
            generic.append(str(hc))
    hand[target_card_id] += 0
    prov_cards = set()
    starter = {"event": set(), "setup": set()}
    activation_sources = 0
    for req in route.get("requirements") or ():
        ch = req.get("chosen") or {}
        p = ch.get("provider") or {}
        tr = ch.get("transform") or {}
        if p.get("card_id"):
            prov_cards.add(int(p["card_id"]))
            activation_sources += 1
        if tr.get("card_id"):
            prov_cards.add(int(tr["card_id"]))
        gk = (req.get("goal") or {}).get("kind")
        if p.get("card_id"):
            (starter["event"] if gk in ("event", "event_any")
             else starter["setup"]).add(int(p["card_id"]))
    deck, extra = Counter(), Counter()
    for cid in prov_cards:
        if cid in hand:
            continue
        (extra if _is_extra(cid) else deck)[cid] += 1
    cards = set(hand) | set(deck) | set(extra) | {int(target_card_id)}
    dead = sorted(cid for cid in hand
                  if cid not in prov_cards and cid != int(target_card_id))
    m = route.get("metrics") or {}
    return {
        "hand_min": dict(hand), "deck_min": dict(deck),
        "extra_min": dict(extra), "generic_constraints": generic,
        "activation_count": activation_sources + 1,
        "normal_summons": int(m.get("normal_summons") or 0),
        "special_summons": int(m.get("special_summons") or 0),
        "tributes": int(m.get("tributes") or 0),
        "turns": int(m.get("turns") or 1),
        "opponent": {k: bool(m.get(k)) for k in (
            "opponent_action", "opponent_choice", "opponent_deck_dep",
            "opponent_specific_resource", "requires_opponent_field")},
        "resolved_card_ids": sorted(cards),
        "dead_or_conditional_draws": dead,
        "starter_cards": sorted(starter["event"]),
        "setup_cards": sorted(starter["setup"]),
        "has_unknown_generic": bool(generic),
    }


def _deck_for(cards, copies):
    d = {int(c): copies for c in cards}
    filler = 0
    if sum(d.values()) > 40:
        # trim evenly to 40, keep at least 1 each
        for c in list(d):
            d[c] = 1
        for c in list(d):
            while sum(d.values()) < 40 and d[c] < copies:
                d[c] += 1
        while sum(d.values()) > 40:
            d.pop(next(reversed(list(d))))
        return d
    while sum(d.values()) < 40:
        filler -= 1
        d[filler] = 1
    return d


def _prob_route(c, deck):
    r = {"hand_min": {str(k): v for k, v in c["hand_min"].items() if v},
         "deck_min": {str(k): v for k, v in
                      ({**c["deck_min"], **c["extra_min"]}).items() if v},
         "generic": []}
    try:
        return P.coverage([r], deck)["probability"]
    except Exception as exc:
        return {"error": f"{type(exc).__name__}: {exc}"}


def analyze(discover_path=None):
    path = discover_path or (common.OUT / "wuzhi_discover_d3.json")
    res = json.loads(open(path, encoding="utf-8").read())
    target = res["card_id"]
    constraints = [constraint_from_route(r, target) for r in res["routes"]]
    all_cards = sorted({c for x in constraints
                        for c in x["resolved_card_ids"]})
    card_routes = defaultdict(set)
    for i, x in enumerate(constraints):
        for c in x["resolved_card_ids"]:
            card_routes[c].add(i)
    shared = {str(c): len(rs) for c, rs in
              sorted(card_routes.items(), key=lambda kv: (-len(kv[1]), kv[0]))}
    dead = Counter(c for x in constraints
                   for c in x["dead_or_conditional_draws"])
    starter = Counter(c for x in constraints for c in x["starter_cards"])
    setup = Counter(c for x in constraints for c in x["setup_cards"])
    base_deck = _deck_for(all_cards, 3)
    distinct_deck = _deck_for(all_cards, 1)
    # marginal copy for a card positively required in opening hands
    pos = Counter(c for x in constraints for c, n in x["hand_min"].items()
                  if n > 0 and c != target)
    top_card = pos.most_common(1)[0][0] if pos else None
    marginal = {}
    if top_card is not None:
        probe = next(x for x in constraints
                     if x["hand_min"].get(top_card, 0) > 0)
        for copies in (1, 2, 3):
            d = dict(base_deck)
            base_total = sum(d.values())
            d[top_card] = copies
            total = sum(d.values())
            if total < 40:
                d[-999] = d.get(-999, 0) + 40 - total
            elif total > 40:
                d[top_card] = max(1, copies - (total - 40))
            marginal[str(copies)] = {
                "card_id": top_card, "copies": copies,
                "deck_size": sum(d.values()),
                "route_coverage": _prob_route(probe, d)}
        marginal["note"] = (
            "probe route hand_min=%s; coverage is opening-hand probability "
            "for this route on a synthetic 40-card deck" %
            {str(k): v for k, v in probe["hand_min"].items() if v})
    route_probs = []
    for c in constraints[:40]:
        d = _deck_for(c["resolved_card_ids"], 3)
        route_probs.append(_prob_route(c, d))
    return {
        "source": str(path), "target": target,
        "n_routes": len(constraints),
        "unique_resource_cards": len(all_cards),
        "base_deck_size": sum(base_deck.values()),
        "distinct_deck_size": sum(distinct_deck.values()),
        "all_distinct_40_feasible_resources": len(all_cards) <= 40,
        "shared_resource_routes": shared,
        "multi_route_card_count": sum(1 for v in shared.values() if v > 1),
        "starter_card_routes": dict(starter.most_common(30)),
        "setup_card_routes": dict(setup.most_common(30)),
        "dead_or_conditional_draw_routes": dict(dead.most_common(30)),
        "constraint_sample": constraints[:3],
        "route_turns": dict(Counter(c["turns"] for c in constraints)),
        "route_opponent_flags": dict(Counter(
            ",".join(k for k, v in c["opponent"].items() if v) or "none"
            for c in constraints)),
        "route_normal_summons": dict(Counter(c["normal_summons"]
                                              for c in constraints)),
        "route_activation_count": dict(Counter(c["activation_count"]
                                               for c in constraints)),
        "marginal_copy_sample": marginal,
        "first_40_route_coverage_synthetic_deck": route_probs,
        "note": "synthetic 40-card decks are probes; generic filter "
                "constraints are omitted from exact probability",
    }


def main():
    out = analyze()
    common.write_json(common.OUT / "route_constraints.json", out)
    print(json.dumps({k: v for k, v in out.items()
                      if k not in ("constraint_sample",
                                   "first_40_route_coverage_synthetic_deck")},
                     ensure_ascii=False, indent=1)[:5000])


if __name__ == "__main__":
    main()
