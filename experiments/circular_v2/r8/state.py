"""Abstract planner state for R8: zones, counters, and cost helpers."""
import copy
from collections import Counter

from .core import decode_level
from .filters import LOCATION_BITS
from .state_util import (_lock_key, _locs, active_locks, add_locks,
                         can_extra_summon, codes_in, effect_key, events_after,
                         field_entries_for, is_extra_db, is_monster_db,
                         is_spell_db, is_trap_db, is_tuner_db, level_of,
                         mark_used, select_candidates, szone_entries_for)

__all__ = [
    "MAIN_ZONES", "EMZ_ZONES", "EXTRA_TYPES", "init_state", "clone",
    "state_key", "free_mseq", "free_sseq", "place_field", "place_szone",
    "add_grave", "add_removed", "take", "codes_in", "field_entries_for",
    "szone_entries_for", "select_candidates", "effect_key", "mark_used",
    "events_after", "active_locks", "can_extra_summon", "add_locks",
    "level_of", "is_tuner_db", "is_monster_db", "is_spell_db", "is_trap_db",
    "is_extra_db",
]

MAIN_ZONES = (0, 1, 2, 3, 4)
EMZ_ZONES = (5, 6)
EXTRA_TYPES = (0x40, 0x2000, 0x800000, 0x4000000)


def init_state(spec):
    return {
        "hand": Counter(int(c) for c in spec.get("hand", ())),
        "deck": Counter(int(c) for c in spec.get("deck", ())),
        "extra": Counter(int(c) for c in spec.get("extra", ())),
        "grave": Counter(), "removed": Counter(),
        "field": {}, "szone": {}, "normal_used": False,
        "used": frozenset(), "be_material": frozenset(),
        "locks": (), "events": frozenset(),
    }


def clone(state):
    s = copy.copy(state)
    for k in ("hand", "deck", "extra", "grave", "removed"):
        s[k] = Counter(state[k])
    s["field"] = {k: dict(v) for k, v in state["field"].items()}
    s["szone"] = {k: dict(v) for k, v in state["szone"].items()}
    s["locks"] = tuple(state.get("locks") or ())
    s["events"] = frozenset(state.get("events") or ())
    return s


def state_key(state):
    return (
        tuple(sorted(state["hand"].items())),
        tuple(sorted(state["deck"].items())),
        tuple(sorted(state["extra"].items())),
        tuple(sorted(state["grave"].items())),
        tuple(sorted(state["removed"].items())),
        tuple((seq, v["code"], v["level"], v.get("position", 1),
               tuple(v.get("materials") or ()),
               bool(v.get("normal_summoned")), bool(v.get("has_level", True)))
              for seq, v in sorted(state["field"].items())),
        tuple((seq, v["code"], bool(v.get("faceup", True)))
              for seq, v in sorted(state["szone"].items())),
        state["normal_used"], state["used"], state["be_material"],
        tuple(sorted(_lock_key(x) for x in state.get("locks") or ())),
        tuple(sorted(state.get("events") or ())),
    )


def free_mseq(state, need_center=False, avoid_center=False, link=False,
              allow_emz=False):
    free_main = [s for s in MAIN_ZONES if s not in state["field"]]
    free_emz = [s for s in EMZ_ZONES if s not in state["field"]]
    if link:
        if free_emz:
            return free_emz[0]
        if free_main:
            return free_main[0]
        return None
    if need_center:
        return 2 if 2 in free_main else None
    if avoid_center:
        rest = [s for s in free_main if s != 2]
        if rest:
            return rest[0]
        if not free_main and allow_emz and free_emz:
            return free_emz[0]
        return 2 if 2 in free_main else (free_emz[0] if allow_emz and free_emz else None)
    if free_main:
        return free_main[0]
    if allow_emz and free_emz:
        return free_emz[0]
    return None


def free_sseq(state):
    for s in range(5):
        if s not in state["szone"]:
            return s
    return None


def place_field(state, code, level, need_center=False, avoid_center=False,
                link=False, allow_emz=False, materials=None, position=1,
                normal_summoned=False, has_level=True):
    seq = free_mseq(state, need_center=need_center,
                    avoid_center=avoid_center, link=link,
                    allow_emz=allow_emz)
    if seq is None:
        return None
    state["field"][seq] = {
        "code": int(code), "level": int(level), "position": int(position),
        "materials": tuple(int(m) for m in (materials or ())),
        "normal_summoned": bool(normal_summoned),
        "has_level": bool(has_level),
    }
    return seq


def place_szone(state, code, faceup=True):
    seq = free_sseq(state)
    if seq is None:
        return None
    state["szone"][seq] = {"code": int(code), "faceup": bool(faceup)}
    return seq


def add_grave(state, code):
    state["grave"][int(code)] += 1


def add_removed(state, code):
    state["removed"][int(code)] += 1


def take(state, loc, code):
    """Remove one copy of code from a logical location (LOCATION_* or short)."""
    code = int(code)
    name = LOCATION_BITS.get(loc, loc)
    if name in ("hand", "deck", "extra", "grave", "removed"):
        if state[name][code] <= 0:
            return False
        state[name][code] -= 1
        if state[name][code] == 0:
            del state[name][code]
        return True
    if name == "field":
        for seq in sorted(state["field"], key=lambda s: (s == 2, s)):
            if state["field"][seq]["code"] == code:
                del state["field"][seq]
                return True
        return False
    if name == "szone":
        for seq in sorted(state["szone"]):
            if state["szone"][seq]["code"] == code:
                del state["szone"][seq]
                return True
        return False
    if name == "onfield":
        return take(state, "field", code) or take(state, "szone", code)
    return False
