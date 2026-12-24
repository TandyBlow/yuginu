"""Candidate scoring and move helpers for supply application."""
from . import matching as M
from . import state as ST
from .state import find_inst

_DEST = {"grave": "grave", "removed": "removed", "hand": "hand",
         "deck": "deck", "to_hand": "hand", "to_deck": "deck"}


def _src_owner(state, uid):
    z, _ = find_inst(state, uid)
    return "opp" if z and z.startswith("opp_") else "self"


def _cand_score(state, desc, kind):
    if desc[0] == "inst":
        return 0
    ident = M.desc_ident(desc)
    flags = ident["flags"]
    try:
        from . import effect_parse as EP
        cs = EP.card_semantics(desc[1])
    except Exception:
        cs = {"effects": []}
    effs = cs.get("effects") or []
    score = 1 if effs else 0
    if kind == "send_to_grave":
        for e in effs:
            if e.get("trigger_subject_self") and "TO_GRAVE" in (
                    e.get("trigger_events") or []):
                return 5
            if e.get("active") and "grave" in (e.get("zones") or []):
                return 4
    elif kind in ("search", "to_hand", "summon"):
        if flags.get("monster") and not flags.get("extra_deck"):
            lv = ident.get("level") or 0
            if 1 <= lv <= 4 and flags.get("normal"):
                score += 1
            for e in effs:
                if e.get("trigger_subject_self") and (
                        "SUMMON_SUCCESS" in (e.get("trigger_events") or [])
                        or "SPSUMMON_SUCCESS" in
                        (e.get("trigger_events") or [])):
                    return 5
                if e.get("active") and "hand" in (e.get("zones") or []):
                    return 4
                if e.get("active") and "mzone" in (e.get("zones") or []):
                    score = max(score, 3)
        else:
            for e in effs:
                if e.get("active") and "hand" in (e.get("zones") or []):
                    return 4
    return score


def _remap_desc(s2, desc):
    if desc[0] == "inst":
        z, inst = find_inst(s2, desc[1]["uid"])
        return ("inst", inst) if inst is not None else desc
    return desc


def _to_deck(s2, desc):
    uid = M.desc_uid(desc)
    if uid is not None:
        z, inst = find_inst(s2, uid)
        if inst is None:
            return None
        s2 = _remove_uid(s2, uid)
        s2.deck[int(inst["cid"])] = s2.deck.get(int(inst["cid"]), 0) + 1
        s2.events.append(M.event(inst, "TO_DECK"))
        return s2
    return s2


def _remove_uid(s2, uid):
    for z in ("hand", "mzone", "emz", "szone", "fzone", "pzone", "grave",
              "removed"):
        setattr(s2, z, [x for x in getattr(s2, z) if x["uid"] != uid])
    return s2


def _card_tokens(eff):
    cid = eff.get("card")
    if not cid:
        return []
    try:
        from . import identity as ID
        return ST.parse_tokens(ID.identity(int(cid)).get("desc") or "")
    except Exception:
        return []


def _fallback_token():
    from . import identity as ID
    return {"code": 0, "name": "token", "desc": "", "name_key": "tok:token",
            "type": ID.TYPE_MONSTER | ID.TYPE_NORMAL, "race_id": 0,
            "attr_id": 0,
            "flags": {"monster": True, "spell": False, "trap": False,
                      "normal": True, "effect": False, "fusion": False,
                      "synchro": False, "tuner": False, "xyz": False,
                      "link": False, "pendulum": False, "extra_deck": False,
                      "vanilla": True},
            "race": "AQUA", "attr": "WATER", "level": 1, "rank": 0,
            "link": 0, "atk": 0, "def": 0, "is_token": True,
            "archetypes": [], "archetype_ids": [], "setcode": 0,
            "scales": (0, 0), "arrows": []}
