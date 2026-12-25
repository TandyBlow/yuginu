"""Experiment B copy-vector enumeration."""
from collections import Counter

from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r254 import profile as PR
from experiments.circular_v2.r255 import deckbuild as DB, probability as PRB
from .experiments_b_parts import FF, FIGHTER, FIRE_BIT, _template34


def copy_vectors():
    base, dropped = _template34()
    fillers = DB.neutral_fillers()[:6]
    rows = []
    for x in range(4):
        for y in range(4):
            main = list(base) + [FF] * x + [FIGHTER] * y + \
                list(fillers[:max(0, 6 - x - y)])
            dc = Counter(main)
            val = DB.validate_counts(main, [])
            cids = list(dc)
            fire_set = set(c for c in cids
                           if int(C.meta(c).get("attribute") or 0) &
                           FIRE_BIT)
            reveal_need = [c for c in cids
                           if any(n.get("kind") == "reveal" and
                                  any(g.get("bits", 0) & FIRE_BIT
                                      for g in (n.get("filter") or {}).get(
                                          "attr_groups") or ())
                                  for n in PR.profile(c).get("needs") or ())]
            tracked = {FF, FIGHTER} | fire_set | set(reveal_need)
            preds = {
                "ff_in_hand": lambda h, t: h.get(FF, 0) >= 1,
                "fighter_in_hand": lambda h, t: h.get(FIGHTER, 0) >= 1,
                "both_in_hand": lambda h, t: h.get(FF, 0) >= 1 and
                h.get(FIGHTER, 0) >= 1,
                "ff_hand_fighter_deck": lambda h, t: h.get(FF, 0) >= 1 and
                dc.get(FIGHTER, 0) - h.get(FIGHTER, 0) >= 1,
                "fire_resource_in_hand": lambda h, t: sum(
                    h.get(c, 0) for c in fire_set) >= 1,
                "reveal_card_and_fire": lambda h, t: sum(
                    h.get(c, 0) for c in reveal_need) >= 1 and sum(
                    h.get(c, 0) for c in fire_set) >= 1,
                "ff_sole_fire_with_reveal": lambda h, t:
                h.get(FF, 0) >= 1 and sum(
                    h.get(c, 0) for c in fire_set) == 1
                and sum(h.get(c, 0) for c in reveal_need) >= 1,
            }
            ev, _d = PRB.eval_events(dc, preds, tracked, 5)
            events = {k: round(v["probability"], 6) for k, v in ev.items()}
            rows.append({
                "x_ff": x, "y_fighter": y, "legal": val["ok"],
                "deck_size": len(main), "n_fire_cids": len(fire_set),
                "reveal_demand_cids": sorted(reveal_need),
                "probabilities": events,
                "ff_chain_tactic": PRB.prob_tactic(
                    dc, {str(FF): 1, str(FIGHTER): 1}, [FF], {}, {})[
                        "probability"],
                "normal_self_summon_tactic": PRB.prob_tactic(
                    dc, {str(FF): 1, str(FIGHTER): 1}, [FF, FIGHTER], {},
                    {})["probability"],
            })
    return {"base_template_size": len(base),
            "template_removed_for_flex": {str(k): v for k, v in
                                          dropped.items()},
            "filler_cids": fillers, "vectors": rows}


def _neutral_fire_host():
    # generic non-FIRE handtrap host (all attributes non-FIRE)
    fill = [c for c in DB.neutral_fillers()
            if not (int(C.meta(c).get("attribute") or 0) & FIRE_BIT)]
    ht = [23434538, 67750322, 73642296]
    main = []
    for c in ht:
        if not (int(C.meta(c).get("attribute") or 0) & FIRE_BIT):
            main.extend([c] * 3)
    for f in fill:
        if len(main) >= 40:
            break
        main.append(f)
    while len(main) < 40:
        for f in fill:
            if len(main) >= 40:
                break
            main.append(f)
    return {"main": main[:40], "extra": [], "side": []}
