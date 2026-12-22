"""Abstract planner state containers and effect-source helpers."""
import copy
from collections import Counter

from .semantics import card_matches_filter

LOC_MAP = {"LOCATION_DECK": "deck", "LOCATION_HAND": "hand",
           "LOCATION_GRAVE": "grave", "LOCATION_MZONE": "field",
           "LOCATION_ONFIELD": "onfield", "LOCATION_SZONE": "szone",
           "LOCATION_REMOVED": "removed"}


def init_state(spec):
    return {
        "hand": Counter(spec.get("hand", ())),
        "deck": Counter(spec.get("deck", ())),
        "extra": Counter(spec.get("extra", ())),
        "grave": Counter(),
        "field": {}, "szone": {}, "normal_used": False,
        "used": frozenset(), "be_material": frozenset(),
    }


def clone(state):
    s = copy.copy(state)
    s["hand"] = Counter(state["hand"])
    s["deck"] = Counter(state["deck"])
    s["extra"] = Counter(state["extra"])
    s["grave"] = Counter(state["grave"])
    s["field"] = {k: dict(v) for k, v in state["field"].items()}
    s["szone"] = dict(state["szone"])
    return s


def state_key(state):
    return (
        tuple(sorted(state["hand"].items())),
        tuple(sorted(state["deck"].items())),
        tuple(sorted(state["extra"].items())),
        tuple(sorted(state["grave"].items())),
        tuple((seq, v["code"], v["level"]) for seq, v in
              sorted(state["field"].items())),
        tuple(sorted(state["szone"].items())),
        state["normal_used"], state["used"], state["be_material"])


def _free_mseq(state, need_center=False, avoid_center=False):
    free = [s for s in range(5) if s not in state["field"]]
    if not free:
        return None
    if need_center:
        return 2 if 2 in free else None
    if avoid_center and 2 in free:
        rest = [s for s in free if s != 2]
        return rest[0] if rest else 2
    return free[0]


def _free_sseq(state):
    free = [s for s in range(5) if s not in state["szone"]]
    return free[0] if free else None


def _codes_in(state, locs):
    out = set()
    for loc in locs:
        name = LOC_MAP.get(loc)
        if name in ("hand", "deck", "grave", "extra"):
            out.update(c for c, n in state[name].items() if n > 0)
        elif name == "field":
            out.update(v["code"] for v in state["field"].values())
        elif name == "szone":
            out.update(state["szone"].values())
        elif name == "onfield":
            out.update(v["code"] for v in state["field"].values())
            out.update(state["szone"].values())
    return out


def _take(state, loc, code):
    name = LOC_MAP.get(loc)
    if name in ("hand", "deck", "grave", "extra"):
        if state[name][code] <= 0:
            return False
        state[name][code] -= 1
        if state[name][code] == 0:
            del state[name][code]
        return True
    return False


def _add_grave(state, code):
    state["grave"][code] += 1


def _place_field(state, code, level, need_center=False, avoid_center=False):
    seq = _free_mseq(state, need_center=need_center,
                     avoid_center=avoid_center)
    if seq is None:
        return None
    state["field"][seq] = {"code": code, "level": level}
    return seq


def _level(facts, code):
    db = (facts.get(code) or {}).get("db") or {}
    return int(db.get("level", 0))


def _type(facts, code):
    db = (facts.get(code) or {}).get("db") or {}
    return int(db.get("type", 0))


def _attr(facts, code):
    db = (facts.get(code) or {}).get("db") or {}
    return int(db.get("attribute", 0))


def _effect_key(code, e):
    idx = e.get("desc_idx")
    return (code, idx if idx is not None else e.get("id"))


def _center_required(fact):
    return bool(fact.get("center_required_effects"))


def _can_use_effect(state, code, e):
    srcs = e.get("source_locations") or ()
    locs = set()
    if "LOCATION_MZONE" in srcs:
        locs.add("field")
    if "LOCATION_SZONE" in srcs:
        locs.add("szone")
    if "LOCATION_GRAVE" in srcs:
        locs.add("grave")
    if "LOCATION_HAND" in srcs:
        locs.add("hand")
    if e.get("self_summon") and "LOCATION_HAND" in srcs:
        return ("hand" in locs and state["hand"][code] > 0)
    if "grave" in locs:
        return (state["grave"][code] > 0 and
                (e.get("event") != "EVENT_BE_MATERIAL" or
                 code in state["be_material"]))
    if "field" in locs:
        for seq, v in state["field"].items():
            if v["code"] == code:
                if e.get("condition_requires_center") and seq != 2:
                    continue
                return True
        return False
    if "szone" in locs:
        return code in state["szone"].values()
    return False


def _mark_used(state, code, e):
    if e.get("count_limit") is not None:
        state["used"] = state["used"] | {_effect_key(code, e)}


def _sel_candidates(state, facts, sel, actor):
    if not sel:
        return []
    out = []
    for c in sorted(_codes_in(state, sel.get("locations") or ())):
        if card_matches_filter(facts.get(c, {"id": c, "db": {}}),
                               sel.get("filter") or {}, exclude_code=actor):
            out.append(c)
    return out
