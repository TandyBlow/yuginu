"""Summon, search, draw and token supply handlers."""
from . import matching as M
from .demands import summon_allowed
from .state import find_inst, free_mzone
from .supplies_move import (_card_tokens, _fallback_token, _remap_desc,
                            _src_owner)


def _cand_score(st, cand, kind):
    from . import supplies as SUP
    return SUP._cand_score(st, cand, kind)


def _apply_self_summon(st, src):
    if not isinstance(src, dict):
        return []
    uid = src.get("uid")
    z, inst = find_inst(st, uid)
    if inst is None:
        return []
    if not summon_allowed(st, inst["ident"], "mzone"):
        return []
    s2 = st.clone()
    _, inst2 = find_inst(s2, uid)
    if z.startswith("opp_"):
        return []
    setattr(s2, z, [x for x in getattr(s2, z) if x["uid"] != uid])
    if free_mzone(s2, include_emz=True) <= 0:
        return []
    if len(s2.mzone) < 5 and not inst2.get("origin_extra"):
        s2.mzone.append(inst2)
    elif len(s2.emz) < 1:
        s2.emz.append(inst2)
    elif len(s2.mzone) < 5:
        s2.mzone.append(inst2)
    else:
        return []
    inst2["prov"] = "self_summoned"
    inst2["faceup"] = True
    inst2["enter_turn"] = s2.turn
    s2.events.append(M.event(inst2, "SPSUMMON_SUCCESS", cause="effect"))
    return [s2]


def _apply_summon(st, s, cap):
    zones = s.get("zones") or ["hand"]
    owner = s.get("owner") or "self"
    filt = s.get("filter") or {}
    cands = M.candidates(st, zones, owner, filt)
    cands.sort(key=lambda c: (-_cand_score(st, c, "summon"), str(c)))
    out = []
    for desc in cands[:cap]:
        ident = M.desc_ident(desc)
        zone_arg = "extra" if desc[0] == "extra" else "mzone"
        if not summon_allowed(st, ident, zone_arg):
            continue
        s2 = st.clone()
        extra_origin = desc[0] == "extra"
        if extra_origin and len(s2.emz) < 1:
            to_zone = "emz"
        elif len(s2.mzone) < 5:
            to_zone = "mzone"
        elif len(s2.emz) < 1:
            to_zone = "emz"
        else:
            continue
        inst = M.move_desc(s2, _remap_desc(s2, desc), to_zone,
                           prov="summoned", faceup=True)
        if inst is None:
            continue
        inst["origin_extra"] = extra_origin
        if desc[0] == "deck":
            s2.flags.setdefault("fetched", []).append(inst["uid"])
        if extra_origin:
            s2.flags.setdefault("extra_summoned", []).append(inst["cid"])
        s2.events.append(M.event(inst, "SPSUMMON_SUCCESS",
                                 cause="effect"))
        out.append(s2)
    return out


def _apply_search(st, s, cap):
    zones = s.get("zones") or ["deck"]
    owner = s.get("owner") or "self"
    filt = s.get("filter") or {}
    cands = M.candidates(st, zones, owner, filt)
    cands.sort(key=lambda c: (-_cand_score(st, c, "search"), str(c)))
    out = []
    for desc in cands[:cap]:
        s2 = st.clone()
        d2 = _remap_desc(s2, desc)
        inst = M.move_desc(s2, d2, "hand", prov="fetched", faceup=True,
                           owner=_src_owner(s2, M.desc_uid(desc)))
        if inst is None:
            continue
        s2.flags.setdefault("fetched", []).append(inst["uid"])
        s2.events.append(M.event(
            inst, "SEARCH" if desc[0] == "deck" else "TO_HAND",
            cause="effect"))
        out.append(s2)
    return out


def _apply_send(st, s, cap):
    zones = s.get("zones") or ["deck"]
    owner = s.get("owner") or "self"
    filt = s.get("filter") or {}
    cands = M.candidates(st, zones, owner, filt)
    cands.sort(key=lambda c: (-_cand_score(st, c, "send_to_grave"),
                              str(c)))
    out = []
    for desc in cands[:cap]:
        s2 = st.clone()
        d2 = _remap_desc(s2, desc)
        origin = desc[0]
        inst = M.move_desc(s2, d2, "grave", prov="sent", faceup=True)
        if inst is None:
            continue
        if origin == "deck":
            s2.flags.setdefault("deck_sent", []).append(inst["uid"])
        s2.events.append(M.event(inst, "TO_GRAVE", cause="effect"))
        out.append(s2)
    return out


def _apply_draw(st, s):
    s2 = st.clone()
    n = int(s.get("count") or 1)
    s2.drawn += n
    s2.events.append(M.event(None, "DRAW", count=n))
    return [s2]


def _apply_tokens(st, eff, s):
    n = int(s.get("count") or 1)
    cs = _card_tokens(eff)
    s2 = st.clone()
    made = 0
    for _ in range(min(n, free_mzone(s2, include_emz=False))):
        tident = cs[0] if cs else _fallback_token()
        inst = s2.new_inst(0, ident=tident, token=True, prov="token")
        s2.mzone.append(inst)
        s2.events.append(M.event(inst, "SPSUMMON_SUCCESS",
                                 cause="token"))
        made += 1
    return [s2] if made > 0 else []
