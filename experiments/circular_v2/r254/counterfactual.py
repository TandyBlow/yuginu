"""Counterfactuals A-F over profiles, graph capability score and attribute needs."""
import copy

from . import paths as P, profile as PR, profile_rules as R

FF = 38339996
FIGHTER = 64612053
GHOST = 14558128
G = 23434538
JIAOLONG = 9091064
LUOCHAN = 29302858


def deck_with(deck, remove=(), add=()):
    rm = {int(x) for x in remove}
    main = [int(x) for x in deck["main"] if int(x) not in rm]
    main.extend(int(x) for x in add)
    return {"main": main, "extra": list(deck.get("extra") or ()),
            "side": list(deck.get("side") or ())}


def _deck_cids(deck):
    cards = list(deck.get("main") or []) + list(deck.get("extra") or [])
    return sorted(set(int(x) for x in cards))


def deck_capability_score(deck):
    """Concrete F(G): realized tags + deck-supported conditional tags."""
    cids = _deck_cids(deck)
    counts = {}
    for c in cids:
        counts[c] = sum(1 for x in deck.get("main") or ()
                        if int(x) == c) + sum(
            1 for x in deck.get("extra") or () if int(x) == c)
    total = 0
    detail = {}
    for c in cids:
        pr = PR.profile(c)
        tags = set(pr["outputs"]["realized"])
        for row in pr["output_rows"]:
            if not row["conditional"] or row["tag"] in tags:
                continue
            if row.get("source") != "r23_semantics":
                continue
            for s in pr["supplies"]:
                if s["eid"] != row["eid"] or not R.filter_is_specific(
                        s["filter"]):
                    continue
                hit = any(
                    (x != c or counts.get(c, 0) >= 2)
                    and R.filter_match(x, s["filter"]) for x in cids)
                if hit:
                    tags.add(row["tag"])
                    break
        detail[c] = sorted(tags)
        total += len(tags)
    return {"score": total, "by_card": detail}


def joint_contribution(deck, a, b):
    """I(A,B;G)=F(A,B;G)-F(A;G)-F(B;G)+F(empty;G), G=deck minus A,B."""
    g = deck_with(deck, remove=[a, b])
    fa = deck_capability_score(deck_with(g, add=[a]))
    fb = deck_capability_score(deck_with(g, add=[b]))
    fab = deck_capability_score(deck_with(g, add=[a, b]))
    f0 = deck_capability_score(g)
    inter = fab["score"] - fa["score"] - fb["score"] + f0["score"]
    return {"a": int(a), "b": int(b), "F_empty": f0["score"],
            "F_a": fa["score"], "F_b": fb["score"], "F_ab": fab["score"],
            "I": inter, "a_tags": fa["by_card"].get(int(a), []),
            "b_tags": fb["by_card"].get(int(b), []),
            "ab_tags": {str(k): v for k, v in fab["by_card"].items()
                        if k in (int(a), int(b))}}


def reveal_attr_summary(deck, attr="FIRE"):
    main = sorted(set(int(x) for x in deck["main"]))
    consumers = []
    for c in main:
        for n in PR.profile(c).get("needs") or ():
            if n["kind"] == "reveal" and ("ATTRIBUTE_" + attr) in \
                    R.attr_names(n["filter"]):
                consumers.append({"cid": c, "eid": n["eid"],
                                  "min_count": n["min_count"],
                                  "attrs": R.attr_names(n["filter"])})
    providers = [c for c in main
                 if PR.profile(c).get("attr_name") == attr]
    return {"attribute": attr, "consumers": consumers,
            "provider_cards": providers, "n_providers": len(providers),
            "n_consumers": len(consumers)}


def _case_metrics(deck, card, attr_override=None, disable_effects=False):
    pr = copy.deepcopy(PR.profile(card))
    if disable_effects:
        pr["outputs"] = {"realized": [], "conditional": []}
        pr["output_rows"] = []
        pr["supplies"] = []
        pr["needs"] = []
        pr["flags"] = {k: False for k in pr["flags"]}
        pr["effects"] = []
    attr = attr_override or pr.get("attr_name")
    main = [int(x) for x in deck["main"]]
    copies = main.count(int(card))
    fire = reveal_attr_summary(deck, "FIRE")
    attr_rev = reveal_attr_summary(deck, attr) if attr else {
        "consumers": [], "n_providers": 0}

    def attr_of(c):
        return attr if int(c) == int(card) else PR.profile(c).get("attr_name")

    fire_providers = sorted({c for c in main if attr_of(c) == "FIRE"})
    chain = False
    if copies > 0 and not disable_effects:
        for s in pr.get("supplies") or ():
            if s["kind"] == "summon" and R.filter_is_specific(s["filter"]) \
                    and R.filter_match(FIGHTER, s["filter"]) \
                    and FIGHTER in main:
                chain = True
    fire_ok = bool(copies > 0 and attr == "FIRE" and fire["consumers"])
    return {
        "card": int(card), "name": P.name(card), "attribute": attr,
        "copies_in_deck": copies,
        "effects_disabled": bool(disable_effects),
        "realized_outputs": pr["outputs"]["realized"],
        "conditional_outputs": pr["outputs"]["conditional"],
        "hand_trap": bool(pr["flags"].get("hand_trap")),
        "self_special": bool(pr["flags"].get("self_special")),
        "deck_summoner": bool(pr["flags"].get("deck_summoner")),
        "searcher": bool(pr["flags"].get("searcher")),
        "supplies_deck_summon_to_fighter": chain,
        "satisfies_fire_reveal": fire_ok,
        "fire_reveal_consumers": fire["n_consumers"],
        "fire_providers": len(fire_providers),
        "fire_provider_cards": fire_providers,
        "attr_reveal_consumers": attr_rev.get("n_consumers", 0),
        "deck_has_fighter": FIGHTER in main,
    }


def firefighter_counterfactuals(deck):
    base = _case_metrics(deck, FF)
    no_ff = deck_with(deck, remove=[FF])
    removed = _case_metrics(no_ff, FF)
    disabled = _case_metrics(deck, FF, disable_effects=True)
    water = _case_metrics(deck, FF, attr_override="WATER")
    cases = {
        "baseline": base,
        "A_removal_from_deck": removed,
        "B_effects_disabled_identity_kept": disabled,
        "C_effects_kept_attribute_to_WATER": water,
        "D_substitute_huiliu_fire_handtrap": _substitute(
            deck, FF, GHOST, "FIRE"),
        "D_substitute_g_earth_handtrap": _substitute(deck, FF, G, "EARTH"),
        "D_substitute_jiaolong_fire_vs": _substitute(
            deck, FF, JIAOLONG, "FIRE"),
        "E_original_host_fire_summary": reveal_attr_summary(deck, "FIRE"),
        "F_joint_contribution": joint_contribution(deck, FF, FIGHTER),
        "F_control_independent_huiliu_luochuan": joint_contribution(
            deck, GHOST, LUOCHAN),
        "F_control_two_independent_fire": joint_contribution(
            deck, GHOST, JIAOLONG),
    }
    return cases


def _substitute(deck, old, new, new_attr):
    dk = deck_with(deck, remove=[old], add=[new])
    m = _case_metrics(dk, new)
    m["substituted_for"] = int(old)
    m["expected_attr"] = new_attr
    return m
