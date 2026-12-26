"""Engine step repair helper for handtrap resilience tests."""
from . import engine_verify as EV, extra as EX
from .interference_tools import (_cost_filter, _fusion_zones, _opp, _replay,
                                 _zlist, _zones_state)


def _repair(pool, route, binding, ash, hand_override=None):
    steps = EV.steps_to_engine(route, binding)
    deck = {"main": binding["main"], "extra": binding["extra"]}
    hand = list(hand_override if hand_override is not None
                else binding["hand"])
    oh, od = _opp(ash, pool, deck["main"])
    for i, s in enumerate(steps):
        if not s.get("costs") and s.get("op") != "fusion_summon":
            continue
        pre = _replay(deck, hand, steps[:i], [], trap_cid=ash,
                      max_prompts=320, opp_hand=oh, opp_deck=od)
        z0 = (pre.get("zones") or {}).get("0") or {}
        if pre.get("mismatch") and pre.get("unclosed_steps"):
            continue
        if s.get("costs"):
            for ci, c in enumerate(s["costs"]):
                z = str(c.get("zone") or "GRAVE").upper()
                present = _zlist(z0, [z])
                if c.get("cid") in present:
                    continue
                flt, _ = _cost_filter(pool, s.get("card"), ci)
                cands = [x for x in present
                         if x != s.get("card") and pool.matches(x, flt)]
                for pick in cands:
                    trial = [dict(x) for x in steps[:i + 1]]
                    trial[i] = dict(s)
                    trial[i]["costs"] = [dict(x) for x in s["costs"]]
                    trial[i]["costs"][ci]["cid"] = int(pick)
                    r = _replay(deck, hand, trial, [], trap_cid=ash,
                                max_prompts=320, opp_hand=oh, opp_deck=od)
                    if r.get("ok") and not r.get("mismatch"):
                        steps = EV.steps_to_engine(route, binding)
                        steps[:i + 1] = trial
                        break
        if s.get("op") == "fusion_summon":
            tgt = int(s["target"])
            z = _fusion_zones(pool, s.get("card"), tgt)
            av_zones = []
            if "HAND" in z:
                av_zones.append("hand")
            if any(x in z for x in ("FIELD", "MZONE")):
                av_zones.append("field")
            if "GRAVE" in z:
                av_zones.append("grave")
            st = _zones_state(z0)
            combos = EX.procedure_combos(pool, tgt, st, av_zones, cap=12)
            for refs in combos:
                mats = [int(r["cid"]) for r in refs]
                trial = [dict(x) for x in steps[:i + 1]]
                trial[i] = dict(s, materials=mats)
                r = _replay(deck, hand, trial, [], trap_cid=ash,
                            max_prompts=320, opp_hand=oh, opp_deck=od)
                if r.get("ok") and not r.get("mismatch"):
                    steps = EV.steps_to_engine(route, binding)
                    steps[:i + 1] = trial
                    break
    return steps
