"""Experiment B: Rescue-ACE Firefighter components, copies, hosts, reveal."""
import time
from collections import Counter

from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r254 import profile as PR
from experiments.circular_v2.r255 import counterfactual as CF
from experiments.circular_v2.r255 import deckbuild as DB, incremental as INC
from experiments.circular_v2.r255 import paths as P, planner as PL
from experiments.circular_v2.r255 import probability as PRB
from experiments.circular_v2.r255 import semantics as SM, synthesize as SY

FF = 38339996
FIGHTER = 64612053
FIRE_BIT = 4


from .experiments_b_parts import (FF, FIGHTER, FIRE_BIT, _base_host, _replace_copies, _template34, card_info, discover_mixed)
from .experiments_b_vectors import copy_vectors


def hosts_compare():
    base = _base_host()
    vs_no_ff = INC.mutate_host(base, remove_main={FF: base["main"].count(FF)},
                               add_main={89631139: 0})["deck"]
    vs_no_fighter = INC.mutate_host(
        base, remove_main={FIGHTER: base["main"].count(FIGHTER)})["deck"]
    # remove FF and add neutral filler
    vs_no_ff = _replace_copies(base, FF, 89631139)
    vs_no_fighter = _replace_copies(base, FIGHTER, 89631139)
    nonfire = _neutral_fire_host()
    fill_set = set(DB.neutral_fillers())
    fills = [c for c in nonfire["main"] if c in fill_set]
    f0, f1 = fills[0], fills[1]
    nonfire_ff = _replace_copies(nonfire, f0, FF, max_n=1)
    nonfire_ff_fighter = _replace_copies(nonfire_ff, f1, FIGHTER, max_n=1)
    replace_ash = _replace_copies(base, 14558128, FIGHTER, max_n=1)
    hosts = {
        "vs_original": base, "vs_no_ff": vs_no_ff,
        "vs_no_fighter": vs_no_fighter, "generic_nonfire": nonfire,
        "generic_plus_ff": nonfire_ff,
        "generic_plus_ff_fighter": nonfire_ff_fighter,
        "vs_replace_1_ash_with_fighter": replace_ash,
    }
    out = {}
    for name, h in hosts.items():
        dc = Counter(int(x) for x in h["main"])
        req_chain = {str(FF): 1, str(FIGHTER): 1}
        inc_chain = INC.incremental(h, req_chain, {})
        inc_ns = INC.incremental(h, {str(FF): 1, str(FIGHTER): 1}, {})
        pc = PRB.prob_tactic(dc, req_chain, [FF], {}, {})
        pn = PRB.prob_tactic(dc, req_chain, [FF, FIGHTER], {}, {})
        fire_set = set(c for c in dc if int(C.meta(c).get("attribute")
                                            or 0) & FIRE_BIT)
        reveal_need = set(c for c in dc if any(
            n.get("kind") == "reveal" and any(
                g.get("bits", 0) & FIRE_BIT for g in
                (n.get("filter") or {}).get("attr_groups") or ())
            for n in PR.profile(c).get("needs") or ()))
        ev = {}
        ht_set = {14558128, 23434538, 67750322, 73642296, FF}
        preds = {
            "fire_in_hand": lambda hc, t: sum(hc.get(c, 0)
                                              for c in fire_set) >= 1,
            "reveal_and_fire": lambda hc, t: sum(
                hc.get(c, 0) for c in reveal_need) >= 1 and
            sum(hc.get(c, 0) for c in fire_set) >= 1,
            "ff_sole_fire_with_reveal": lambda hc, t: hc.get(FF, 0) >= 1 and
            sum(hc.get(c, 0) for c in fire_set) == 1 and
            sum(hc.get(c, 0) for c in reveal_need) >= 1,
            "handtrap_in_hand": lambda hc, t: sum(
                hc.get(c, 0) for c in ht_set) >= 1,
        }
        evr, _d = PRB.eval_events(
            dc, preds, fire_set | reveal_need | ht_set | {FF, FIGHTER}, 5)
        ev = {k: v["probability"] for k, v in evr.items()}
        out[name] = {
            "main_size": len(h["main"]), "validation": DB.validate_counts(
                h["main"], h["extra"]),
            "ff_copies": dc.get(FF, 0), "fighter_copies": dc.get(FIGHTER, 0),
            "incremental_chain": inc_chain, "incremental_normal": inc_ns,
            "prob_chain_start": pc["probability"],
            "prob_normal_self_summon": pn["probability"],
            "capabilities": ev,
            "n_fire_cards": sum(dc[c] for c in fire_set),
            "n_reveal_demand": sum(dc[c] for c in reveal_need),
            "reveal_demand_cids": sorted(reveal_need),
            "fire_cids": sorted(c for c in fire_set),
        }
    return out


def reveal_value_analysis():
    base = _base_host()
    main = [int(x) for x in base["main"]]
    dc = Counter(main)
    fire_set = set(c for c in dc if int(C.meta(c).get("attribute")
                                        or 0) & FIRE_BIT)
    reveal_need = set(c for c in dc if any(
        n.get("kind") == "reveal" and any(
            g.get("bits", 0) & FIRE_BIT for g in
            (n.get("filter") or {}).get("attr_groups") or ())
        for n in PR.profile(c).get("needs") or ()))
    preds = {
        "fire_resource_in_hand": lambda h, t: sum(
            h.get(c, 0) for c in fire_set) >= 1,
        "reveal_card_and_fire": lambda h, t: sum(
            h.get(c, 0) for c in reveal_need) >= 1 and
        sum(h.get(c, 0) for c in fire_set) >= 1,
        "ff_in_hand_and_reveal_card": lambda h, t: h.get(FF, 0) >= 1 and
        sum(h.get(c, 0) for c in reveal_need) >= 1,
        "fighter_in_hand_and_reveal_card": lambda h, t:
        h.get(FIGHTER, 0) >= 1 and
        sum(h.get(c, 0) for c in reveal_need) >= 1,
        "ff_sole_fire_with_reveal": lambda h, t: h.get(FF, 0) >= 1 and
        sum(h.get(c, 0) for c in fire_set) == 1 and
        sum(h.get(c, 0) for c in reveal_need) >= 1,
        "fighter_sole_fire_with_reveal": lambda h, t:
        h.get(FIGHTER, 0) >= 1 and
        sum(h.get(c, 0) for c in fire_set) == 1 and
        sum(h.get(c, 0) for c in reveal_need) >= 1,
        "two_fire_with_reveal": lambda h, t: sum(
            h.get(c, 0) for c in fire_set) >= 2 and
        sum(h.get(c, 0) for c in reveal_need) >= 1,
    }
    evr, _d = PRB.eval_events(dc, preds, fire_set | reveal_need |
                              {FF, FIGHTER}, 5)
    events = {k: v["probability"] for k, v in evr.items()}
    return {
        "schema": "r255_exp_b_reveal_v1",
        "fire_cids": sorted(fire_set),
        "fire_names": [{"cid": c, "name": P.name(c),
                        "count": dc[c]} for c in sorted(fire_set)],
        "reveal_demand_cids": sorted(reveal_need),
        "reveal_demand_names": [{"cid": c, "name": P.name(c),
                                 "count": dc[c]} for c in sorted(reveal_need)],
        "events": events,
        "state_effects": {
            "kept_in_hand": "FIRE reveal resource available and handtrap still usable",
            "activated_or_leaves_hand": "leaves hand to GY/field; loses FIRE hand reveal ability and handtrap option; FF e2 also loses hand self-release position",
            "reveal_then_activate": "VS reveal effects (select_matching cost) do not consume the revealed FIRE monster; FF remains usable afterwards; if FF activates as handtrap it leaves hand",
            "fighter_in_hand_vs_deck": "Fighter in hand enables FIRE reveal and hand self-special on R-ACE summon; Fighter in deck enables FF e2 deck summon then field e3 draw",
        },
    }


def run_b(opts=None):
    t0 = time.time()
    info = {"ff": card_info(FF), "fighter": card_info(FIGHTER)}
    disc = discover_mixed(opts)
    vectors = copy_vectors()
    hosts = hosts_compare()
    reveal = reveal_value_analysis()
    return {"schema": "r255_exp_b_v1", "info": info,
            "discovery": disc, "copy_vectors": vectors,
            "hosts": hosts, "reveal": reveal,
            "timing_sec": round(time.time() - t0, 2)}
