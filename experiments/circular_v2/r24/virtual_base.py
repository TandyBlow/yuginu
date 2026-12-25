"""R24 virtual card library (in-memory only; never written to cards.cdb)."""
from experiments.circular_v2.r23 import identity as ID
from experiments.circular_v2.r231 import patches
from experiments.circular_v2.r231.virtual_builders import (
    _eff, _extra_lock, _filter, _link_materials, _reg, _search,
    _self_supply, _term_supply)

ARCH = 0x7801
CIDS = {
    "BODY": 910002001, "TERM_TRAP": 910002002, "HANDTRAP": 910002003,
    "HANDTRAP_HOPT": 910002004, "HANDTRAP_2": 910002005,
    "HANDTRAP_3": 910002006, "S_NS_SEARCH": 910002010,
    "S_NS_SUMMON": 910002011, "S_SS_EMPTY": 910002012,
    "S_SS_FREE": 910002013, "EXT_FIELD": 910002014,
    "EXT_DISCARD": 910002015, "G_DISCARD": 910002016,
    "D_DISCARD": 910002017, "EXTRA_NORMAL": 910002018,
    "CALLER": 910002019, "SHARED_SS": 910002020,
    "S_NS_SEARCH2": 910002021, "EXT_FIELD_TERM": 910002023,
    "LOCKER": 910002030, "SUPPORT_PROTECT": 910002031,
    "LINK1": 910002040, "D_A": 910002050, "D_B": 910002051,
    "D_B_USE": 910002052, "D_RET": 910002053,
    "E2_A": 910002060, "E2_B": 910002061, "E3_A": 910002062,
    "E3_B": 910002063, "E3_C": 910002064,
    "RAND_DRAW1": 910002070, "RAND_DRAW2": 910002071,
    "DET_SEARCH": 910002072, "RAND_MILL": 910002073,
    "DET_MILL": 910002074,
}
ARCH_F = _filter(setcards=[ARCH])
MON = {"mask": ID.TYPE_MONSTER, "names": ["TYPE_MONSTER"], "all": False}


def _m(vid, name, effects, level=4, atk=1500, defn=1000, attr=1,
       race=1, setcode=ARCH, desc=None):
    return _reg(vid, name, ID.TYPE_MONSTER | ID.TYPE_EFFECT,
                desc or ("R24 virtual %s." % name), effects, level=level,
                atk=atk, defn=defn, attr=attr, race=race,
                setcode=setcode)


def _spell(vid, name, effects, desc=None):
    return _reg(vid, name, ID.TYPE_SPELL,
                desc or ("R24 virtual %s." % name), effects)


def _send_grave(not_codes=None, typemask=None):
    tg = [{"mask": typemask, "names": [], "all": False}] if typemask else []
    f = _filter(not_codes=list(not_codes or ()), type_groups=tg)
    return {"kind": "send_to_grave", "filter": f, "zones": ["hand"],
            "owner": "self", "count": 1, "alt": None, "to": "grave",
            "discard": True, "text_fallback": True}


def _summon(codes=None, zones=None, not_codes=None, filt=None):
    f = filt or _filter(codes=list(codes or ()),
                        not_codes=list(not_codes or ()))
    return {"kind": "summon", "filter": f,
            "zones": list(zones or ["deck"]), "owner": "self", "count": 1,
            "alt": None, "to": "mzone", "text_fallback": True}


def _on_summon(vid, supplies, events=None, hopt=None, eid="e1", zones=None):
    return _eff(vid, eid, "trigger_optional", zones or ["mzone"], supplies,
                trigger=True, events=events or ["SUMMON_SUCCESS"],
                hopt=hopt)


def _have_arch_hand(codes=None, exclude_self=True, min_count=1, filt=None):
    f = filt or _filter(codes=list(codes or ()))
    return {"kind": "have_zone", "zones": ["hand"], "owner": "self",
            "filter": f, "min_count": int(min_count), "consume": False,
            "exclude_self": exclude_self}


def cleanup():
    for vid in CIDS.values():
        ID._VIRTUAL.pop(vid, None)
        patches._VIRTUAL_SEMANTICS.pop(vid, None)


def deck(main, extra=None, name="r24_virtual"):
    return {"name": name, "main": [int(x) for x in main],
            "extra": [int(x) for x in extra or ()], "side": [],
            "path": "virtual"}
