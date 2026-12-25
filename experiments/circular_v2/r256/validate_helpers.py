"""Natural-hand sampling, category tags and fallback planner search."""
import random
from collections import Counter

from . import planner_fix as PL, replay as RP, tactics as TA
from . import tactics_slots as TS

CATS = ("one_card_start", "pseudo_one_start", "two_card_combo",
        "multi_starters", "duplicate_names", "many_handtraps",
        "search_target_in_hand", "no_obvious_starter", "backup_after_loss")


def sample_hands(main_arr, n, seed):
    rng = random.Random(int(seed))
    out = []
    for _ in range(int(n)):
        idx = rng.sample(range(len(main_arr)), 5)
        out.append(sorted(int(main_arr[i]) for i in idx))
    return out


def _named_h_cids(t):
    return {int(s["cid"]) for s in t.get("H") or ()
            if s.get("k") == "named"}


def _categories(hand, hits, tactics, sem, named_d):
    cats = []
    hs = [(t, a) for t, a in hits
          if any(x in (t.get("tags") or ()) for x in
                 ("search", "xyz_summon", "revive", "summon_deck",
                  "destroy", "draw", "set_szone", "negate", "removal",
                  "granted_negate"))]
    if any(t.get("category") == "one_card" for t, _ in hs):
        cats.append("one_card_start")
    if any(t.get("category") == "pseudo_one" for t, _ in hs):
        cats.append("pseudo_one_start")
    if any(t.get("category") == "two_card" for t, _ in hs):
        cats.append("two_card_combo")
    starters = set()
    for t, _ in hs:
        starters |= _named_h_cids(t)
    if len(starters) >= 2 or len(hs) >= 2:
        cats.append("multi_starters")
    if any(n >= 2 for n in Counter(hand).values()):
        cats.append("duplicate_names")
    ht = sum(1 for c in hand if (sem.get(c) or {}).get("hand_trap"))
    if ht >= 2:
        cats.append("many_handtraps")
    if any(c in named_d for c in hand):
        cats.append("search_target_in_hand")
    if not hits:
        cats.append("no_obvious_starter")
    if len(hits) >= 2:
        first_h = _named_h_cids(hits[0][0])
        for t, a in hits[1:]:
            if not (_named_h_cids(t) & first_h) or \
                    any(c not in first_h for c in _named_h_cids(t)):
                cats.append("backup_after_loss")
                break
    return cats


def _fallback_search(hand, deck, deck_c, extra_c, pool, tactics, seen_ids):
    found = []
    mains = set(int(c) for c in pool.get("main_cids") or ())
    for cid in sorted(set(hand)):
        r = PL.plan_from_start([cid], sorted(mains),
                               {"max_depth": 3, "max_states": 30,
                                "max_plans": 1, "target_cap": 2})
        for plan in r.get("plans") or []:
            si = TS.slots_from_r255(plan)
            rec = TA.from_r255(plan, si)
            if any(int(c) not in mains for c in rec["required_main"]):
                continue
            asg = RP.feasible_for_hand(rec, deck_c[0], deck_c[1], hand)
            if asg is None:
                continue
            ev = RP.replay_tactic(rec, deck, hand, asg)
            if ev.get("ok"):
                found.append({"start": int(cid), "tactic_id": rec["id"],
                              "new_tactic": rec["id"] not in seen_ids,
                              "H": rec["H"], "D": rec["D"],
                              "steps": rec["steps"], "evidence": ev})
    return found
