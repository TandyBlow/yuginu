"""Idle-phase ranking and extra-deck enable/link-cost helpers."""
from . import goals as G
from . import heuristic as H
from . import v2_features as VF


def _cards_of(choice):
    return [c.get("code", 0) for c in (choice.get("cards") or [])]


def _label_effect_names(label, code):
    for part in label.split(":"):
        if part.startswith("d") and part[1:].isdigit():
            desc = int(part[1:])
            di = desc - code * 16
            if 0 <= di < 16:
                eff = VF.effect_info(code, di)
                return VF.effect_provision_names(eff)
    return set()


def _enables_extra(obs, player, ctx, m, include_hand=False):
    if not obs or m.get("kind") != "monster" or m.get("extra"):
        return False
    field = [c for c in G._faceup_mz(obs, player) if c.get("code")]
    codes = [c["code"] for c in field]
    if include_hand:
        hcodes = list(G._zone_codes(obs, player, "hand"))
        if m.get("code") in hcodes:
            hcodes.remove(m["code"])
        codes += hcodes
    if not codes:
        return False
    extras = G._zone_codes(obs, player, "extra")
    if not extras and ctx is not None:
        extras = (getattr(ctx, "own_deck", None) or {}).get("extra", [])
    lvl, tuner = m.get("level", 0), m.get("tuner")
    fmeta = [VF.meta(c) for c in codes]
    fmeta = [x for x in fmeta if not x.get("extra") and
             x.get("kind") == "monster"]
    has_tuner = any(x.get("tuner") for x in fmeta)
    synchro_ok = xyz_ok = False
    for fm in fmeta:
        for cid in extras:
            em = VF.meta(cid)
            if em.get("xyz") and not fm.get("link") and fm.get("level") == lvl:
                xyz_ok = True
            if em.get("synchro") and tuner and has_tuner:
                continue
            if em.get("synchro") and fm.get("tuner") != tuner and \
                    fm.get("level", 0) + lvl == em.get("level"):
                synchro_ok = True
    return 2 if synchro_ok else (1 if xyz_ok else 0)


def _link_cost(obs, player, m):
    field = [c for c in G._faceup_mz(obs, player) if c.get("code")]
    need = max(1, m.get("level", 1))
    items = []
    for c in field:
        fm = VF.meta(c["code"])
        rating = fm.get("level", 1) if fm.get("link") else 1
        items.append((max(1, rating), fm["atk_eff"]))
    if not items:
        return 0.0
    best, min_len = None, (1 if need <= 1 else 2)
    for mask in range(1, 1 << len(items)):
        if mask.bit_count() < min_len:
            continue
        if sum(items[i][0] for i in range(len(items))
               if mask >> i & 1) != need:
            continue
        cost = sum(items[i][1] for i in range(len(items))
                   if mask >> i & 1)
        best = cost if best is None else min(best, cost)
    if best is None:
        atks = sorted(a for _, a in items)
        best = sum(atks[:min(len(atks), need)])
    return float(best)


def _idle_rank(choice, obs, player, ctx, cap):
    label = choice["label"]
    pref = label.split(":", 1)[0]
    opp_lp = int(obs["lp"][1 - player])
    if pref == "to_bp":
        return -50.0 if cap >= opp_lp else 40.0
    if pref == "to_ep":
        return 90.0
    codes = _cards_of(choice)
    code = codes[0] if codes else 0
    m, f = (VF.meta(code), VF.features(code)) if code else ({}, {})
    if pref in ("spsummon", "summon"):
        atk = m.get("atk_eff", 0)
        bonus = 100.0 if f.get("special_summon") else 0.0
        pen = 60.0 if f.get("attack_restrict") else 0.0
        if f.get("ss_restrict"):
            pen += 30.0
        lv = m.get("level", 0)
        trib = 0 if lv <= 4 else (1 if lv <= 6 else 2)
        if pref == "summon":
            base = -55.0 if _enables_extra(obs, player, ctx, m) else 0.0
            if f.get("self_ss") or (f.get("special_summon") and f.get("from_hand")):
                base += 60.0
            return base - atk * 0.01 - bonus * 0.001 + pen * 0.01 + trib * 50.0
        if m.get("extra"):
            if m.get("link") and obs:
                cost = _link_cost(obs, player, m)
                base = -15.0
                lvl = m.get("level", 0)
                if 2 <= lvl <= 3 and (f.get("special_summon") or
                                      f.get("revive")):
                    base -= 30.0
                if atk >= 2000 and (f.get("negate") or f.get("chain_negate")):
                    base -= 20.0
                if lvl >= 2:
                    base -= (lvl - 2) * 10.0
                return base + (cost - atk) * 0.01 + pen * 0.01
            if m.get("synchro"):
                return -70.0 - atk * 0.01 + pen * 0.01
            return -35.0 - atk * 0.01 + pen * 0.01
        return -30.0 - atk * 0.01 - bonus * 0.001 + pen * 0.01
    if pref == "activate":
        loc = None
        parts = label.split(":")
        if len(parts) >= 3 and parts[2].isdigit():
            loc = int(parts[2])
        u = H.choice_utility(code, ctx)
        if m.get("pendulum") and loc == 2:
            return 35.0 - u * 0.001
        names = _label_effect_names(label, code)
        if names:
            if "place_field" in names:
                return -70.0 - u * 0.001
            if "special_summon" in names:
                return -70.0 - u * 0.001
            if names & {"search", "draw"}:
                return -45.0 - u * 0.001
            return 20.0 - u * 0.001
        if f.get("place_field"):
            return -70.0 - u * 0.001
        if f.get("special_summon") or f.get("revive"):
            return -30.0 - u * 0.001
        if f.get("search") or f.get("draw"):
            return -45.0 - u * 0.001
        return 20.0 - u * 0.001
    if pref in ("sset", "mset"):
        return 50.0
    if pref == "reposition":
        return 60.0
    return 70.0
