"""Generic resource extraction from compact state deltas."""
import re
from collections import Counter

from ..r18 import v2_features as VF
from . import card_meta as CM

from .resources_feature import (CN_RACE, OWN_ZONES, BASE_ZONES, PUBLIC_ZONES, EFFECT_NAMES, _FEAT, feature, _semantic_provs, _feat_summary, _raw_effects, new_effects, restriction_tags, _ss_restrict_info)



def card_resource(code, zone, position=None, extra=None):
    m = CM.meta(code)
    flags = CM.type_flags(code)
    res = {
        "kind": "card", "code": int(code) if code is not None else None,
        "zone": zone, "position": position,
        "name": m.get("name", ""),
        "patterns": CM.patterns(code) + [f"zone:{zone}"],
        "is_monster": flags["monster"], "is_spell": flags["spell"],
        "is_trap": flags["trap"], "is_extra": CM.is_extra_deck(code),
        "level": (m.get("level") & 0xff) if m.get("level") else None,
        "race": m.get("race_name"), "attr": m.get("attr_name"),
        "atk": m.get("atk"), "def": m.get("def"),
        "features": _feat_summary(code),
    }
    if extra:
        res.update(extra)
    return res


def zone_items(cs, zone):
    if zone != "overlay":
        return [(c.get("code"), c.get("position"))
                for c in cs["own"].get(zone, [])
                if c.get("code") is not None]
    out = []
    for c in cs["own"].get("mzone", []):
        for code in (c.get("overlay") or []):
            if code is not None:
                out.append((code, None))
    return out


def inventory(cs):
    out = []
    for zone in OWN_ZONES:
        for code, pos in zone_items(cs, zone):
            out.append(card_resource(code, zone, pos))
    return out


def zone_counts(cs):
    return {z: Counter(code for code, _ in zone_items(cs, z))
            for z in OWN_ZONES}


def deck_count(cs, viewer=1):
    dc = cs.get("deck_counts")
    if isinstance(dc, list) and len(dc) > viewer:
        return int(dc[viewer])
    return None


def _positions(cs, zone):
    out = {}
    for code, pos in zone_items(cs, zone):
        out.setdefault(code, []).append(pos)
    return out


def diff_zones(before, after):
    cb, ca = zone_counts(before), zone_counts(after)
    consumed, produced, modified = [], [], []
    for z in OWN_ZONES:
        for code, n in (cb[z] - ca[z]).items():
            consumed.append({"code": code, "zone": z, "count": int(n)})
        for code, n in (ca[z] - cb[z]).items():
            pos = (_positions(after, z).get(code) or [None])
            produced.append({"code": code, "zone": z, "count": int(n),
                             "position": pos[0]})
    for z in ("mzone", "szone"):
        pb, pa = _positions(before, z), _positions(after, z)
        for code in sorted(set(pb) & set(pa)):
            if sorted(pb[code]) != sorted(pa[code]):
                modified.append({"code": code, "zone": z,
                                 "before": sorted(pb[code]),
                                 "after": sorted(pa[code])})
    return {"consumed": consumed, "produced": produced,
            "modified": modified}


def lp_deltas(before, after, viewer=1):
    lb, la = before.get("lp") or [0, 0], after.get("lp") or [0, 0]
    opp = 1 - viewer if viewer in (0, 1) else 0
    try:
        own = int(la[viewer]) - int(lb[viewer])
        o = int(la[opp]) - int(lb[opp])
    except Exception:
        own, o = 0, 0
    return {"own_lp_delta": own, "opp_lp_delta": o,
            "lp_paid": max(0, -own), "lp_gained": max(0, own),
            "damage_dealt": max(0, -o)}




def effect_use_info(op, code=None):
    """HOPT/activation identity inferred from generic card text."""
    code = code or op.get("code")
    if not code:
        return None
    m = CM.meta(code)
    desc = m.get("desc") or ""
    if "1回合" not in desc and "回合" not in desc:
        return None
    hopt_name = ("这个卡名" in desc or "卡名" in desc) and "1回合" in desc
    key = None
    if hopt_name:
        tag = op.get("desc") if op.get("desc") is not None else "trigger"
        key = f"{code}:{tag}"
    return {"code": code, "desc": op.get("desc"),
            "hopt_name": bool(hopt_name), "hopt_key": key,
            "text_mentions_sopt": "1回合1次" in desc or
            "1回合只能使用1次" in desc}
