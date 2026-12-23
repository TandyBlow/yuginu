"""Pendulum state wrappers: pzone slots, face-up extra, select/codes helpers."""
from collections import Counter

from ..r8 import core
from ..r8.core import TYPE_PENDULUM, decode_level
from ..r8.filters import LOCATION_BITS, card_matches_filter
from .pendulum_orig import ORIG

PEND_TYPE = TYPE_PENDULUM


def init_state(spec):
    s = ORIG["init_state"](spec)
    s["pzone"] = {}
    s["extra_faceup"] = Counter()
    return s

def clone(state):
    s = ORIG["clone"](state)
    s["pzone"] = dict(state.get("pzone") or {})
    s["extra_faceup"] = Counter(state.get("extra_faceup") or {})
    return s

def state_key(state):
    return ORIG["state_key"](state) + (
        tuple(sorted((state.get("pzone") or {}).items())),
        tuple(sorted((state.get("extra_faceup") or {}).items())))

def take(state, loc, code):
    code = int(code)
    if loc == "LOCATION_EXTRA_FACEUP" or loc == "extra_faceup":
        ef = state.get("extra_faceup") or {}
        if ef.get(code, 0) <= 0:
            return False
        ef[code] -= 1
        if ef[code] == 0:
            del ef[code]
        return True
    name = LOCATION_BITS.get(loc, loc)
    if name == "pzone":
        pz = state.get("pzone") or {}
        for slot, c in list(pz.items()):
            if int(c) == code:
                del pz[slot]
                return True
        return False
    return ORIG["take"](state, loc, code)

def free_sseq(state):
    pz = set((state.get("pzone") or {}).keys())
    for s in range(5):
        if s not in state["szone"] and s not in pz:
            return s
    return None

def codes_in(state, locs):
    out = set(ORIG["codes_in"](state, locs))
    names = [LOCATION_BITS.get(x, x) for x in (locs or ())]
    if any(n in ("szone", "pzone", "onfield") for n in names):
        out.update(int(c) for c in (state.get("pzone") or {}).values())
    if any(n in ("extra_faceup", "onfield") for n in names):
        out.update(int(c) for c, n in (state.get("extra_faceup") or {}).items()
                   if n > 0)
    return out

def _loc_names(locs):
    names = set()
    for loc in locs or ():
        name = LOCATION_BITS.get(loc, loc)
        if loc == "LOCATION_EXTRA_FACEUP":
            name = "extra_faceup"
        if name == "onfield":
            names.update(("field", "szone", "pzone"))
        else:
            names.add(name)
    return names

def select_candidates(state, facts, sel, actor=None):
    if not sel:
        return []
    filt = sel.get("filter") or {}
    names = _loc_names(sel.get("locations"))
    actor_db = (facts.get(int(actor)) or {}).get("db") if actor else None
    found, seen = [], set()

    def add(code, runtime=None):
        code = int(code)
        if code in seen:
            return
        db = (facts.get(code) or {}).get("db")
        if runtime:
            db = dict(db or {})
            db.update(runtime)
        if card_matches_filter(db, filt, exclude_code=actor, actor_db=actor_db):
            seen.add(code)
            found.append(code)

    for name in names:
        if name in ("hand", "deck", "extra", "grave", "removed",
                    "extra_faceup"):
            src = state.get("extra_faceup") if name == "extra_faceup" else \
                state.get(name, {})
            for c, n in sorted((src or {}).items()):
                if n > 0:
                    add(c)
        elif name == "field":
            for _seq, v in sorted(state["field"].items()):
                add(v["code"], {"normal_summoned": v.get("normal_summoned")})
        elif name in ("szone", "pzone"):
            for _seq, v in sorted(state["szone"].items()):
                add(v["code"])
            for _seq, c in sorted((state.get("pzone") or {}).items()):
                add(c)
    return found

def is_pendulum(facts, code):
    db = ((facts or {}).get(int(code)) or {}).get("db") or {}
    return bool(int(db.get("type", 0)) & PEND_TYPE)

def level_of(facts, code):
    db = ((facts or {}).get(int(code)) or {}).get("db") or {}
    return decode_level(db)

def scale_of(facts, code, side):
    db = ((facts or {}).get(int(code)) or {}).get("db") or {}
    l, r = core.pendulum_scales(db)
    return l if side == 0 else r
