"""Compile an abstract plan into a legal deck, hand and engine checks."""
from collections import Counter

from experiments.circular_v2.r251 import cards as C
from . import deckbuild as DB, paths as P, semantics as SM, support_index as SI

OP_CHECK = {"search": "in_hand", "send_to_grave": "in_grave",
            "summon_self": "in_field", "summon_deck": "in_field",
            "summon_from_hand": "in_field", "revive": "in_field",
            "set_szone": "in_szone", "normal_summon": "in_field"}
REINFORCE = 32807846
TROOPER = 85087012


from .compile_checks import _checks, role_map


def _required(plan):
    main, extra = Counter(), Counter()
    def put(cid, n=1, from_extra=False):
        if cid is None:
            return
        cid = int(cid)
        if from_extra or C.is_extra(cid):
            extra[cid] += n
        else:
            main[cid] += n
    for c in plan.get("hand_init") or ():
        put(c)
    for o in plan.get("outcomes") or ():
        for mv in o.get("moves") or ():
            t = mv.get("target")
            if t is None or mv.get("op") in ("destroy",):
                continue
            if str(mv.get("from") or "").upper() == "DECK":
                put(t)
    for s in plan.get("steps") or ():
        c = s.get("card")
        if c is not None and not (int(c) in main or int(c) in extra):
            put(c)
        for x in s.get("targets") or ():
            if x and not (int(x) in main or int(x) in extra):
                put(x)
        for x in s.get("discard") or ():
            if x and int(x) not in main and int(x) not in extra:
                put(x)
        for cst in s.get("costs") or ():
            x = cst.get("cid")
            if x and int(x) not in main and int(x) not in extra:
                put(x)
    for sup in plan.get("support") or ():
        c = sup.get("cid")
        if c is not None and (int(c) in main or int(c) in extra):
            continue
    return main, extra


def _opp_env(plan):
    env = {"opp_hand": [], "opp_mzone": [], "opp_szone": [], "opp_actions": [],
           "opp_deck": None}
    ext = plan.get("external") or []
    need_turn = False
    for e in ext:
        k = e.get("kind")
        if k == "opp_monster_effect_on_field":
            if not any(m["code"] == TROOPER for m in env["opp_mzone"]):
                env["opp_mzone"].append({"code": TROOPER, "position": 1,
                                         "sequence": len(env["opp_mzone"])})
                env["opp_actions"].append({"op": "activate",
                                           "card": TROOPER, "effect": "e1"})
                need_turn = True
        elif k == "opp_add_to_hand":
            if REINFORCE not in env["opp_hand"]:
                env["opp_hand"].append(REINFORCE)
                flt = {"type_groups": [{"mask": 1, "names": ["TYPE_MONSTER"],
                                        "all": False}],
                       "race_groups": [{"names": ["RACE_WARRIOR"],
                                        "bits": 1}],
                       "level_max": 4}
                sup = SI.first_support(flt, limit=1, zone="DECK")
                tgt = sup[0] if sup else 40044918
                if env["opp_deck"] is None:
                    env["opp_deck"] = _opp_deck(tgt)
                env["opp_actions"].append({"op": "activate",
                                           "card": REINFORCE, "effect": "e1",
                                           "search": [tgt]})
        elif k == "opp_field_card":
            cid = int(e.get("cid"))
            if not any(m["code"] == cid for m in env["opp_mzone"]):
                env["opp_mzone"].append({"code": cid, "position": 1,
                                         "sequence": len(env["opp_mzone"])})
        elif k in ("opponent_turn",):
            return {"error": "unsupported_external:" + str(k)}
        else:
            return {"error": "unsupported_external:" + str(k)}
    if need_turn and not env["opp_deck"]:
        env["opp_deck"] = _opp_deck(89631139)
    return env


def _opp_deck(keep):
    d, _ = DB.build_deck({int(keep): 3}, size=40)
    return d["main"]


def compile_plan(plan, host_deck=None):
    main, extra = _required(plan)
    errors = []
    for cid, n in main.items():
        if n > DB.MAX_COPIES:
            errors.append({"kind": "copy_limit", "cid": cid, "count": n})
    for cid, n in extra.items():
        if n > DB.MAX_COPIES:
            errors.append({"kind": "copy_limit", "cid": cid, "count": n})
    if sum(extra.values()) > DB.EXTRA_MAX:
        errors.append({"kind": "extra_too_large", "size": sum(extra.values())})
    hand_req = [int(x) for x in plan.get("hand_init") or ()]
    if len(hand_req) > 5:
        errors.append({"kind": "hand_too_large", "size": len(hand_req)})
    if errors:
        return {"ok": False, "errors": errors,
                "required_main": dict(main), "required_extra": dict(extra),
                "hand": hand_req}
    try:
        deck, fillers = DB.build_deck(main, extra)
    except ValueError as exc:
        return {"ok": False, "errors": [{"kind": "deck_build",
                                         "error": str(exc)}],
                "required_main": dict(main), "required_extra": dict(extra),
                "hand": hand_req}
    try:
        hand, hand_fillers = DB.deal_hand(deck, hand_req)
    except ValueError as exc:
        return {"ok": False, "errors": [{"kind": "hand_deal",
                                         "error": str(exc)}],
                "required_main": dict(main), "required_extra": dict(extra),
                "hand": hand_req}
    env = _opp_env(plan)
    if env.get("error"):
        return {"ok": False, "errors": [{"kind": env["error"]}],
                "required_main": dict(main), "required_extra": dict(extra),
                "hand": hand_req}
    checks = _checks(plan)
    host = None
    if host_deck:
        xm = Counter(int(x) for x in host_deck.get("main") or ())
        xe = Counter(int(x) for x in host_deck.get("extra") or ())
        inc_main, inc_extra = {}, {}
        for cid, n in main.items():
            miss = max(0, int(n) - int(xm.get(cid, 0)))
            if miss:
                inc_main[str(cid)] = miss
        for cid, n in extra.items():
            miss = max(0, int(n) - int(xe.get(cid, 0)))
            if miss:
                inc_extra[str(cid)] = miss
        host = {"inc_main": inc_main, "inc_extra": inc_extra,
                "c_main": sum(inc_main.values()),
                "c_extra": sum(inc_extra.values()), "x_main": dict(xm),
                "x_extra": dict(xe)}
    return {
        "ok": True, "errors": [],
        "deck": deck, "deck_fillers": fillers,
        "hand": hand, "hand_required": hand_req,
        "hand_fillers": hand_fillers,
        "engine_steps": [dict(s) for s in plan.get("steps") or ()],
        "checks": checks, "opp_env": env,
        "required_main": {str(k): int(v) for k, v in main.items()},
        "required_extra": {str(k): int(v) for k, v in extra.items()},
        "roles": role_map(plan),
        "host": host,
        "deck_validation": DB.validate_counts(deck["main"], deck["extra"]),
    }


def card_labels(cids):
    return {str(int(c)): P.label(int(c)) for c in cids}
