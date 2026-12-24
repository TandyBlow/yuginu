"""Builders for in-memory virtual cards and effects."""
from experiments.circular_v2.r23 import identity as ID

from . import patches


def _filter(**kw):
    out = {"type_groups": [], "race_groups": [], "attr_groups": [],
           "setcards": [], "codes": [], "not_codes": [], "negated": [],
           "level_min": None, "level_max": None, "level_eq": None,
           "rank_min": None, "rank_max": None, "rank_eq": None,
           "link_min": None, "link_max": None, "link_eq": None,
           "attack_min": None, "attack_max": None, "attack_eq": None,
           "defense_min": None, "defense_max": None, "defense_eq": None,
           "tuner": None, "faceup": None, "locations": [], "abilities": [],
           "raw": []}
    out.update(kw)
    return out


def _eff(vid, eid, kind, zones, supplies, demands=None, locks=None,
         trigger=False, events=None, active=True, hopt=None):
    return {
        "card": vid, "eid": eid, "kind": kind, "types": [], "ranges": [],
        "categories": [], "count_limit": None, "hopt_key": hopt,
        "mandatory": False, "zones": list(zones),
        "trigger_events": list(events or ()), "trigger_subject_self": trigger,
        "trigger_cond_name": None, "trigger_filter": None,
        "trigger_exclude_self": False, "trigger_min_count": 1,
        "active": active, "passive": not active, "trigger_like": trigger,
        "trap_activation": False, "needs_prior_set": False,
        "demands": list(demands or ()), "conditions": [],
        "supplies": list(supplies), "locks": list(locks or ()),
        "capabilities": [], "unmodeled": [], "status": "ok", "spans": [],
    }


def _ident(vid, name, type_bits, desc, level=4, atk=1800, defn=1200,
           attr=1, race=1, setcode=0):
    overlay = {"type": type_bits, "atk_raw": atk, "def_raw": defn,
               "level_raw": level, "race_id": race, "attr_id": attr,
               "setcode": setcode, "name": name, "desc": desc}
    ID.register_virtual(vid, 0, overlay, desc=desc, name=name)
    return ID.identity(vid)


def _reg(vid, name, type_bits, desc, effects, level=4, atk=1800,
         defn=1200, attr=1, race=1, setcode=0, materials=None):
    ident = _ident(vid, name, type_bits, desc, level, atk, defn, attr,
                   race, setcode)
    sem = {"identity": ident, "effects": effects, "materials": materials,
           "locks": [], "v2_present": True, "status": "ok",
           "procedures": [], "all_locks": [], "indexed": {}}
    patches.register_virtual_semantics(vid, sem)
    return sem


def _self_supply(x=None):
    return [{"kind": "self_summon", "filter": {}, "owner": "self",
             "count": 1, "alt": None, "from_self": True,
             "activation_zones": ["hand"]}]


def _search(codes=None, typemask=None):
    tg = [{"mask": typemask, "names": [], "all": False}] if typemask else []
    return {"kind": "search", "filter": _filter(codes=list(codes or ()),
                                                type_groups=tg),
            "zones": ["deck"], "owner": "self", "count": 1, "alt": None,
            "to": "hand", "text_fallback": True}


def _extra_lock(vid):
    fn = {"node": "FunctionDef", "span": 1, "params": ["e", "c"],
          "body": {"node": "Block", "body": [{"node": "ReturnStep",
                   "span": 2, "values": [{"node": "Invoke", "rt_det": True,
                   "obj": {"node": "Name", "id": "c"},
                   "method": "IsLocation",
                   "args": [{"node": "ConstRef",
                             "name": "LOCATION_EXTRA"}]}]}]},
          "role": "handler"}
    return {"card": vid, "effect": "e1@activate",
            "kind": "cannot_special_summon",
            "code": "EFFECT_CANNOT_SPECIAL_SUMMON",
            "fn_name": "virtual.splimit", "fn": fn, "turn": True,
            "serial": True, "span": 3, "owner_effect": "e1",
            "resolved_on_action": True}


def _xyz_materials(vid, lv):
    part = {"raw": "%d星怪兽×2" % lv,
            "filter": _filter(type_groups=[{"mask": ID.TYPE_MONSTER,
                                            "names": ["TYPE_MONSTER"],
                                            "all": True}], level_eq=lv),
            "patterns": ["monster", "level:%d" % lv], "count": 2,
            "at_least": False}
    return {"kind": "xyz", "text": part["raw"], "status": "ok",
            "parts": [part], "source": vid, "notes": [], "link_rating": 0}


def _link_materials(vid):
    part = {"raw": "怪兽1只",
            "filter": _filter(type_groups=[{"mask": ID.TYPE_MONSTER,
                                            "names": ["TYPE_MONSTER"],
                                            "all": True}]),
            "patterns": ["monster"], "count": 1, "at_least": False,
            "link_rating": 1}
    return {"kind": "link", "text": "怪兽1只", "status": "ok",
            "parts": [part], "source": vid, "notes": [], "link_rating": 1}


def _term_supply():
    return {"kind": "interaction", "type": "destroy", "owner": "self",
            "filter": {}, "count": 1, "alt": None, "text_fallback": True,
            "needs_window": False}
