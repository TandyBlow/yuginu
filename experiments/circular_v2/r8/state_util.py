"""State selection, effect usage, events, locks and card-type predicates."""
from .core import TYPE_LINK, TYPE_MONSTER, TYPE_SPELL, TYPE_TRAP, TYPE_TUNER, \
    decode_level
from .filters import LOCATION_BITS, card_matches_filter
from .locks import lock_allows

EXTRA_TYPES = (0x40, 0x2000, 0x800000, 0x4000000)


def _lock_key(lock):
    return tuple(sorted((k, str(v)) for k, v in lock.items()
                        if k not in ("raw",)))


def _locs(text_locs):
    out = set()
    for loc in text_locs or ():
        name = LOCATION_BITS.get(loc, loc)
        if name == "onfield":
            out.update(("field", "szone"))
        else:
            out.add(name)
    return out


def codes_in(state, locs):
    names = _locs(locs)
    out = set()
    for name in names:
        if name in ("hand", "deck", "extra", "grave", "removed"):
            out.update(c for c, n in state[name].items() if n > 0)
        elif name == "field":
            out.update(v["code"] for v in state["field"].values())
        elif name == "szone":
            out.update(v["code"] for v in state["szone"].values())
    return out


def field_entries_for(state, code=None):
    out = []
    for seq, v in sorted(state["field"].items()):
        if code is None or v["code"] == code:
            out.append((seq, v))
    return out


def szone_entries_for(state, code=None):
    out = []
    for seq, v in sorted(state["szone"].items()):
        if code is None or v["code"] == code:
            out.append((seq, v))
    return out


def select_candidates(state, facts, sel, actor=None):
    if not sel:
        return []
    filt = sel.get("filter") or {}
    names = _locs(sel.get("locations"))
    actor_db = (facts.get(int(actor)) or {}).get("db") if actor else None
    found, seen = [], set()

    def add(code, runtime=None):
        if code in seen:
            return
        db = (facts.get(code) or {}).get("db")
        if runtime:
            db = dict(db or {})
            db.update(runtime)
        if card_matches_filter(db, filt, exclude_code=actor,
                               actor_db=actor_db):
            seen.add(code)
            found.append(code)

    for name in names:
        if name in ("hand", "deck", "extra", "grave", "removed"):
            for c, n in sorted(state[name].items()):
                if n > 0:
                    add(int(c))
        elif name in ("field", "szone"):
            for _seq, v in sorted(state[name].items()):
                add(int(v["code"]),
                    {"normal_summoned": v.get("normal_summoned")}
                    if name == "field" else None)
    return found


def effect_key(code, e):
    if e.get("count_limit_group"):
        return (int(code), "limit", e.get("count_limit_group"))
    return (int(code), e.get("id") if e.get("id") is not None else
            e.get("desc_idx"))


def mark_used(state, code, e):
    if e.get("count_limit") is not None:
        state["used"] = state["used"] | {effect_key(code, e)}


def events_after(facts, prev_state, step):
    op = step.get("op")
    out = set()
    if op == "normal_summon":
        out.add(("EVENT_SUMMON_SUCCESS", int(step.get("target", 0) or 0)))
    if op in ("self_special", "special_summon", "synchro", "xyz", "link"):
        out.add(("EVENT_SPSUMMON_SUCCESS", int(step.get("target", 0) or 0)))
    if op in ("synchro", "xyz", "link"):
        result = int(step.get("target", 0) or 0)
        for m in step.get("materials") or ():
            out.add(("EVENT_BE_MATERIAL", int(m), result))
    if op in ("search", "recover", "place_zone"):
        out.add(("EVENT_CUSTOM_ABSTRACT", 0))
    step_actor = int(step.get("actor", 0) or 0)
    fact = facts.get(step_actor) or {}
    e = next((x for x in fact.get("effects", ())
              if x.get("id") == step.get("effect_id")), None)
    kind = (e or {}).get("kind", "")
    if kind.startswith("trigger") or kind == "quick":
        out |= set(prev_state.get("events") or ())
    return frozenset(out)


def active_locks(state, facts):
    out = list(state.get("locks") or ())
    for v in state["field"].values():
        fact = facts.get(v["code"]) or {}
        for lock in (fact.get("locks") or {}).get("static", ()):
            out.append(lock)
    return out


def can_extra_summon(state, facts, target_code):
    tdb = (facts.get(int(target_code)) or {}).get("db")
    for lock in active_locks(state, facts):
        if lock.get("unknown"):
            continue
        if not lock_allows(lock, tdb):
            return False
    return True


def add_locks(state, locks):
    if not locks:
        return
    cur = list(state.get("locks") or ())
    seen = {_lock_key(x) for x in cur}
    for lock in locks:
        if lock.get("unknown"):
            continue
        k = _lock_key(lock)
        if k not in seen:
            seen.add(k)
            cur.append(lock)
    state["locks"] = tuple(cur)


def level_of(db):
    return decode_level(db)


def is_tuner_db(db):
    return bool(int((db or {}).get("type", 0)) & TYPE_TUNER)


def is_monster_db(db):
    return bool(int((db or {}).get("type", 0)) & TYPE_MONSTER)


def is_spell_db(db):
    return bool(int((db or {}).get("type", 0)) & TYPE_SPELL)


def is_trap_db(db):
    return bool(int((db or {}).get("type", 0)) & TYPE_TRAP)


def is_extra_db(db):
    return bool(int((db or {}).get("type", 0)) & sum(EXTRA_TYPES))
