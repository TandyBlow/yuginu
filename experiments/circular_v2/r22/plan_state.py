"""Planner state, resource matching helpers and goal predicates."""
import copy
from collections import Counter

from . import card_meta as CM
from . import resources as RS


def initial_state(spec, opp_lp=8000, viewer=1):
    main = list(spec.get("deck") or [])
    hand = list(spec.get("hand") or main[:6])
    rest = list(main)
    for c in hand:
        if c in rest:
            rest.remove(c)
    cards = {z: {} for z in RS.OWN_ZONES}
    for c in hand:
        cards["hand"][c] = cards["hand"].get(c, 0) + 1
    for c in spec.get("extra") or []:
        cards["extra"][c] = cards["extra"].get(c, 0) + 1
    lp = spec.get("lp")
    if isinstance(lp, list):
        lp = lp[viewer] if len(lp) > viewer else 8000
    return {
        "cards": cards,
        "deck": dict(Counter(rest)),
        "lp": int(lp if lp is not None else 8000),
        "opp_lp": int(opp_lp), "normal_summon": 1,
        "used_effects": [], "restrictions": [], "damage_dealt": 0,
        "random_used": False,
    }


def copy_state(st):
    return {
        "cards": {z: dict(v) for z, v in st["cards"].items()},
        "deck": dict(st["deck"]), "lp": st["lp"],
        "opp_lp": st["opp_lp"], "normal_summon": st["normal_summon"],
        "used_effects": list(st["used_effects"]),
        "restrictions": [dict(r) for r in st["restrictions"]],
        "damage_dealt": st["damage_dealt"],
        "random_used": st.get("random_used", False),
    }


def state_key(st):
    cards = tuple(sorted((z, tuple(sorted(c.items())))
                         for z, c in st["cards"].items() if c))
    restr = tuple(sorted(tuple(sorted((k, str(v)) for k, v in r.items()))
                         for r in st["restrictions"]))
    return (cards, tuple(sorted(st["deck"].items())), st["lp"],
            st["opp_lp"], st["normal_summon"],
            tuple(sorted(st["used_effects"])), restr,
            st["damage_dealt"])


def _add_count(d, code, n=1):
    if n > 0:
        d[code] = d.get(code, 0) + n


def _remove_count(d, code, n):
    if d.get(code, 0) < n:
        return False
    d[code] -= n
    if d[code] <= 0:
        d.pop(code, None)
    return True


def _patterns_match(code, pats):
    cp = set(CM.patterns(code))
    return all(p in cp for p in pats if not str(p).startswith("zone:"))


def grave_extra_type_count(codes):
    types = set()
    for code in codes or []:
        fl = CM.type_flags(code)
        for t in ("fusion", "synchro", "xyz", "ritual"):
            if fl.get(t):
                types.add(t)
    return len(types)


def profile_battle_atk(code, obs, grave_codes=None):
    base = int(CM.meta(code).get("atk") or 0)
    if not isinstance(obs, dict):
        return base
    by = obs.get("battle_atk_by_grave_types")
    if by and grave_codes is not None:
        k = grave_extra_type_count(grave_codes)
        vals = []
        for ck, atk in by.items():
            try:
                cnt = int(ck)
            except Exception:
                continue
            if cnt <= k:
                vals.append(int(atk or 0))
        if vals:
            return max([base] + vals)
        return base
    return max(base, int(obs.get("max_battle_atk") or 0))


def field_attack(state, attack_profile=None):
    d = state["cards"].get("mzone") or {}
    total, best, n = 0, 0, 0
    excluded = set()
    attack_limit_one = False
    player_blocked = False
    for r in state.get("restrictions") or []:
        k = r.get("kind")
        if k == "attack_limit" and r.get("value") == "one_attacker":
            attack_limit_one = True
        if k == "player_cannot_attack":
            player_blocked = True
        if k == "cannot_attack" and r.get("source"):
            excluded.add(r.get("source"))
    if player_blocked:
        return 0
    prof = attack_profile or {}
    grave_codes = list((state["cards"].get("grave") or {}).keys())
    for code, cnt in d.items():
        feat = RS.feature(code)
        if feat.get("cannot_attack") or feat.get("cannot_direct_attack"):
            continue
        if code in excluded:
            continue
        m = CM.meta(code)
        if not CM.type_flags(code).get("monster"):
            continue
        atk = int(m.get("atk") or 0)
        obs = prof.get(str(code)) or {}
        atk = profile_battle_atk(code, obs, grave_codes)
        if atk <= 0:
            continue
        for _ in range(cnt):
            total += atk
            best = max(best, atk)
            n += 1
    return max(best, 0) if attack_limit_one else total


def goal_met(state, goal, attack_profile=None):
    k = (goal or {}).get("kind")
    if k == "lethal":
        return field_attack(state, attack_profile) >= int(
            goal.get("opp_lp", state["opp_lp"]))
    if k == "field_atk_min":
        return field_attack(state, attack_profile) >= int(
            goal.get("amount", 1))
    if k == "damage_min":
        return state.get("damage_dealt", 0) >= int(goal.get("amount", 1))
    if k == "has_card":
        code = goal.get("code")
        zones = [goal["zone"]] if goal.get("zone") else RS.OWN_ZONES
        return any(state["cards"].get(z, {}).get(code, 0) >=
                   int(goal.get("count", 1)) for z in zones)
    if k == "resource":
        zone = goal.get("zone") or "mzone"
        pats = goal.get("patterns") or ["monster"]
        need = int(goal.get("count", 1))
        got = 0
        for code, cnt in (state["cards"].get(zone) or {}).items():
            if _patterns_match(code, pats):
                got += cnt
        return got >= need
    if k == "level4_count_min":
        got = sum(cnt for code, cnt in
                  (state["cards"].get("mzone") or {}).items()
                  if "level:4" in set(CM.patterns(code)))
        return got >= int(goal.get("count", 2))
    if k == "grave_extra_types_min":
        return grave_extra_type_count(
            (state["cards"].get("grave") or {}).keys()) >= int(
                goal.get("count", 1))
    if k == "extra_deck_summoned":
        return any(CM.is_extra_deck(code) for code in
                   (state["cards"].get("mzone") or {}))
    if k == "negate_available":
        for code in state["cards"].get("mzone") or {}:
            f = RS.feature(code)
            if f.get("negate") or f.get("chain_negate"):
                return True
        return False
    if k == "all_of":
        return all(goal_met(state, g, attack_profile)
                   for g in goal.get("goals") or [])
    if k == "any_of":
        return any(goal_met(state, g, attack_profile)
                   for g in goal.get("goals") or [])
    return False


def state_summary(state, attack_profile=None):
    def zone(z):
        return [{"code": c, "count": n, "name": CM.name(c)}
                for c, n in sorted((state["cards"].get(z) or {}).items())]
    return {
        "lp": state["lp"], "opp_lp": state["opp_lp"],
        "field_attack": field_attack(state, attack_profile),
        "hand": zone("hand"), "mzone": zone("mzone"),
        "grave": zone("grave"), "removed": zone("removed"),
        "overlay": zone("overlay"), "extra_count": sum(
            (state["cards"].get("extra") or {}).values()),
        "deck_count": sum(state["deck"].values()),
        "normal_summon": state["normal_summon"],
        "used_effects": list(state["used_effects"]),
        "restrictions": list(state["restrictions"]),
        "damage_dealt": state["damage_dealt"],
    }
