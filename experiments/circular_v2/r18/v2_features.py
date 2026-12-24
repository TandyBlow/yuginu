"""Load V2 provision/requirement features and card stats from local caches."""
import sqlite3
from pathlib import Path

from ..r12 import common
from ..r16 import decks

INDEX = common.CACHE / "index_v2.sqlite3"
_CACHE = {}
_META = {}
_EFFECTS = {}
_CONN = None

PROV_SET = {
    "special_summon", "self_special_summon", "search", "to_hand", "draw",
    "destroy", "send_to_grave", "banish", "to_deck", "recover",
    "place_field", "level_change", "attribute_change", "negate_effect",
    "negate_activation", "negate_related_chain", "disable_card",
    "disable_effect", "restrict_special_summon", "restrict_activate",
    "grant_effect", "passive_effect",
}


def _conn():
    global _CONN
    if _CONN is None:
        _CONN = sqlite3.connect(f"file:{INDEX}?mode=ro", uri=True)
    return _CONN


def reset_cache():
    _CACHE.clear()
    _META.clear()
    _EFFECTS.clear()


def card_effects(cid):
    cid = int(cid)
    if cid not in _EFFECTS:
        out = []
        try:
            import json
            row = _conn().execute(
                "select json from card where card_id=?", (cid,)).fetchone()
            if row and row[0]:
                out = json.loads(row[0]).get("effects", [])
        except Exception:
            out = []
        _EFFECTS[cid] = out
    return _EFFECTS[cid]


def effect_info(cid, desc_idx):
    """V2 effect record matching the engine description index."""
    for e in card_effects(cid):
        if e.get("desc_idx") == desc_idx:
            return e
    return None


def effect_provision_names(eff):
    out = set()
    if not eff:
        return out
    for p in eff.get("provisions", ()) or ():
        for key in ("kind", "op", "name", "code"):
            v = p.get(key)
            if isinstance(v, str):
                out.add(v)
    return out


def meta(cid):
    cid = int(cid)
    if cid not in _META:
        m = common.card_meta(cid)
        lv = int(m.get("level_raw", 0))
        kind = "monster" if (m.get("type", 0) & 1) else (
            "spell" if m.get("type", 0) & 2 else "trap")
        sub = m.get("type", 0)
        _META[cid] = {
            "code": cid, "name": m["name"], "desc": m.get("desc", ""),
            "type": int(m.get("type", 0)), "race": int(m.get("race", 0)),
            "attribute": int(m.get("attribute", 0)), "atk": int(m.get("atk", 0)),
            "def": int(m.get("def", 0)), "level": lv & 0xff,
            "tuner": bool(int(m.get("type", 0)) & 0x1000),
            "scale_l": (lv >> 16) & 0xff, "scale_r": (lv >> 24) & 0xff,
            "kind": kind,
            "link": bool(sub & 0x4000000), "xyz": bool(sub & 0x800000),
            "synchro": bool(sub & 0x2000), "fusion": bool(sub & 0x40),
            "pendulum": bool(sub & 0x1000000), "ritual": bool(sub & 0x80),
            "extra": bool(sub & (0x40 | 0x2000 | 0x800000 | 0x4000000)),
            # "?" ATK uses negative raw; DEF is only an optimistic bound.
            "atk_eff": (int(m.get("atk", 0)) if int(m.get("atk", 0)) >= 0
                        else max(0, int(m.get("def", 0)))),
        }
    return _META[cid]


def features(cid):
    cid = int(cid)
    if cid in _CACHE:
        return _CACHE[cid]
    provs, reqs = set(), set()
    try:
        provs = {r[0] for r in _conn().execute(
            "select distinct name from provision where card_id=?", (cid,))
            if r[0]}
        reqs = {r[0] for r in _conn().execute(
            "select distinct name from requirement where card_id=?", (cid,))
            if r[0]}
    except Exception:
        pass
    m = meta(cid)
    allp = " ".join(sorted(provs))
    allr = " ".join(sorted(reqs))
    names = provs | reqs
    feat = {
        "code": cid, "provisions": sorted(provs), "requirements": sorted(reqs),
        "special_summon": bool(provs & {"special_summon", "self_special_summon"}),
        "self_ss": "self_special_summon" in provs,
        "search": bool(provs & {"search", "to_hand"}),
        "draw": "draw" in provs,
        "negate": any("negate" in p for p in provs),
        "chain_negate": bool(provs & {
            "negate_effect", "negate_activation", "negate_related_chain"}),
        "destroy": bool(provs & {"destroy", "send_to_grave", "banish"}),
        "revive": "special_summon" in provs and not ("self_special_summon" in provs),
        "place_field": "place_field" in provs,
        "level_change": "level_change" in provs,
        "attr_change": "attribute_change" in provs,
        "ss_restrict": "restrict_special_summon" in provs,
        "cannot_attack": ("EFFECT_CANNOT_ATTACK" in names or
                          "CANNOT_ATTACK" in names),
        "attack_announce_restrict": ("EFFECT_CANNOT_ATTACK_ANNOUNCE" in names),
        "cannot_direct_attack": any(
            "CANNOT_DIRECT_ATTACK" in n for n in names),
        "extra_attack": bool(names & {
            "EFFECT_EXTRA_ATTACK", "EFFECT_EXTRA_ATTACK_MONSTER"}),
        "direct_attack": "EFFECT_DIRECT_ATTACK" in names,
        "attack_restrict": ("CANNOT_ATTACK" in allp or
                            "CANNOT_ATTACK" in allr),
        "activate_restrict": "restrict_activate" in provs,
        "costly": "cost" in reqs,
        "from_hand": "LOCATION_HAND" in allr or "LOCATION_HAND" in allp,
        "from_grave": "LOCATION_GRAVE" in allr or "LOCATION_GRAVE" in allp,
        "from_deck": "LOCATION_DECK" in allr or "LOCATION_DECK" in allp,
        "from_extra": "LOCATION_EXTRA" in allr or "LOCATION_EXTRA" in allp,
        "be_material": "EVENT_BE_MATERIAL" in allr,
    }
    feat["utility"] = {
        "body": 1.0 if (feat["special_summon"] or m["kind"] == "monster") else 0.0,
        "search": 0.8 if feat["search"] else 0.0,
        "draw": 0.5 if feat["draw"] else 0.0,
        "revive": 0.5 if feat["revive"] else 0.0,
        "negate": -0.3 if feat["chain_negate"] else 0.0,
        "risk": (-0.4 if feat["attack_restrict"] else 0.0)
                + (-0.2 if feat["ss_restrict"] else 0.0),
    }
    _CACHE[cid] = feat
    return feat


def deck_cards(path):
    d = decks.parse_ydk(path)
    return d["main"], d["extra"]


def deck_features(path):
    main, extra = deck_cards(path)
    return features_for_lists(main, extra)


def features_for_lists(main, extra):
    main, extra = list(main), list(extra)
    return {
        "main": main, "extra": extra,
        "main_counts": _counts(main), "extra_counts": _counts(extra),
        "features": {c: features(c) for c in set(main + extra)},
    }


def _counts(seq):
    out = {}
    for c in seq:
        out[c] = out.get(c, 0) + 1
    return out


def is_extra_card(cid):
    return bool(meta(cid).get("extra"))


def card_label(cid):
    m = meta(cid)
    return m["name"] or str(cid)
