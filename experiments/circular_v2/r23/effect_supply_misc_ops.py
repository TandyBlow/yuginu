"""Supply handlers for misc effects, set/place, equip and controls."""
import re

from . import effect_util as U
from .effect_supply_match import _exists_for


def _emit_misc_op(b, o, name, tgt, f, zones, owner, desc, alt):
    meta = b.fresh_meta
    if name == "draw":
        cnt = 1
        m = re.search(r"抽\s*(\d+)\s*张", desc)
        if m:
            cnt = int(m.group(1))
        b.add({"kind": "draw", "count": cnt, "random": True,
               "owner": "self", "zones": [], "filter": {},
               "alt": alt})
        return True
    if name == "damage":
        b.add({"kind": "damage", "value": U.text_damage(desc),
               "owner": "opp", "zones": [], "filter": {},
               "alt": alt})
        return True
    if name == "recover":
        m = re.search(r"回复\s*(\d+)", desc)
        b.add({"kind": "recover", "value": int(m.group(1)) if m else None,
               "owner": "self", "filter": {}, "zones": [], "alt": alt})
        return True
    if name == "set_szone":
        ex = _exists_for(meta, zones, f, owner)
        zz = zones or (ex["zone"] if ex else []) or ["hand", "deck"]
        if ex and U.filter_empty(f):
            f = ex["filter"]
        b.mark(ex)
        same_turn = any(w in desc for w in (
            "盖放的回合也能发动", "在盖放的回合也能发动",
            "在盖放的回合发动", "盖放的回合发动"))
        b.add({"kind": "set", "filter": f, "zones": zz, "owner": owner,
               "count": 1, "alt": alt, "same_turn": same_turn,
               "to": "szone"})
        return True
    if name == "place_field":
        ex = _exists_for(meta, zones, f, owner)
        zz = zones or (ex["zone"] if ex else []) or ["hand", "deck"]
        if ex and U.filter_empty(f):
            f = ex["filter"]
        b.mark(ex)
        b.add({"kind": "place_field", "filter": f, "zones": zz,
               "owner": owner, "count": 1, "alt": alt,
               "to": "fzone"})
        return True
    if name == "equip":
        ex = _exists_for(meta, zones, f, owner)
        zz = zones or (ex["zone"] if ex else []) or ["hand", "deck"]
        if ex and U.filter_empty(f):
            f = ex["filter"]
        b.mark(ex)
        b.add({"kind": "equip", "filter": f, "zones": zz, "owner": owner,
               "count": 1, "alt": alt})
        return True
    if name in ("control_change", "control_swap"):
        b.add({"kind": "steal", "filter": f, "zones": zones or ["mzone"],
               "owner": "opp", "count": 1, "alt": alt})
        return True
    if name == "discard":
        b.add({"kind": "discard_effect", "filter": f,
               "zones": zones or ["hand"], "owner": owner, "count": 1,
               "alt": alt})
        return True
    if name == "normal_summon":
        b.add({"kind": "extra_normal_summon", "filter": f,
               "zones": ["hand"], "owner": "self", "count": 1,
               "alt": alt})
        return True
    if name == "change_position":
        b.add({"kind": "position", "filter": f, "zones": zones or ["mzone"],
               "owner": owner, "count": 1, "alt": alt})
        return True
    if name == "overlay":
        b.add({"kind": "overlay", "filter": f, "zones": [], "owner": "self",
               "count": 1, "alt": alt})
        return True
    return False
