"""Abstract Synchro/Xyz/Link summon operators derived from V2/Lua facts."""
import itertools

from .actions_link import link_combos
from .core import TYPE_LINK, decode_level
from .filters import card_matches_filter
from .mix_rules import mix_combo_ok
from .state import (add_grave, can_extra_summon, clone, field_entries_for,
                    is_monster_db, is_tuner_db, place_field)


def _db(facts, code):
    return (facts.get(int(code)) or {}).get("db")


def _extra_codes(state, facts, method):
    out = []
    for code, n in sorted(state["extra"].items()):
        if n <= 0:
            continue
        fact = facts.get(int(code)) or {}
        proc = fact.get("procedure") or {}
        if proc.get("method") == method and proc.get("known"):
            out.append(int(code))
    return out


def _extra_factor(facts, target_code):
    fact = facts.get(target_code) or {}
    proc = fact.get("procedure") or {}
    tdb = fact.get("db")
    if not tdb:
        return None
    return fact, proc, tdb, decode_level(tdb)


def _filter_ok(db, filter_entry, target_db, entry=None):
    if not filter_entry:
        return True
    filt = filter_entry.get("filter") if isinstance(filter_entry, dict) else filter_entry
    if not filt:
        return True
    if entry is not None and db is not None:
        db = dict(db)
        db["normal_summoned"] = bool(entry.get("normal_summoned"))
    return card_matches_filter(db, filt, actor_db=target_db)


def _synchro_combos(state, facts, target_code, fact, proc, tdb, target_level):
    fields = [(seq, v) for seq, v in field_entries_for(state)
              if v["level"] > 0 and v.get("has_level", True)]
    if not fields:
        return
    mix = bool(proc.get("mix"))
    min_nt = int(proc.get("min_non_tuners") or 1)
    max_nt = proc.get("max_non_tuners")
    min_m = max(2, int(proc.get("min_materials") or 2))
    tuner_filter = proc.get("tuner_filter")
    nt_filter = proc.get("non_tuner_filter")
    max_size = min(len(fields), 5 if mix else
                   (1 + (int(max_nt) if max_nt else 4)))
    sizes = range(max(2, min_m), max_size + 1)
    for size in sizes:
        for combo in itertools.combinations(fields, size):
            vs = [v for _s, v in combo]
            if sum(v["level"] for v in vs) != target_level:
                continue
            tuners = [(s, v) for s, v in combo if is_tuner_db(_db(facts, v["code"]))]
            non = [(s, v) for s, v in combo if not is_tuner_db(
                _db(facts, v["code"]))]
            if mix:
                if size < min_m:
                    continue
                entries = [(seq, v["code"]) for seq, v in combo]
                if not mix_combo_ok(proc, entries, facts, tdb):
                    continue
            else:
                if len(tuners) != 1:
                    continue
                if len(non) < min_nt or (max_nt is not None and len(non) > int(max_nt)):
                    continue
                tdb_row = _db(facts, tuners[0][1]["code"])
                if not _filter_ok(tdb_row, tuner_filter, tdb,
                                  entry=tuners[0][1]):
                    continue
                if not all(_filter_ok(_db(facts, v["code"]), nt_filter, tdb,
                                      entry=v)
                           for _s, v in non):
                    continue
            if not can_extra_summon(state, facts, target_code):
                continue
            ns = clone(state)
            if ns["extra"][target_code] <= 0:
                continue
            ns["extra"][target_code] -= 1
            if ns["extra"][target_code] == 0:
                del ns["extra"][target_code]
            mats = []
            for seq, v in combo:
                mat = ns["field"].pop(seq)
                add_grave(ns, mat["code"])
                mats.append(mat["code"])
            nc = bool(fact.get("center_required_effects"))
            zone = place_field(ns, target_code, target_level, need_center=nc,
                               avoid_center=not nc, allow_emz=True)
            if zone is None:
                continue
            ns["be_material"] = state["be_material"] | set(mats)
            step = {"op": "synchro", "target": target_code,
                    "materials": sorted(mats), "zone": zone}
            if tuners:
                step["tuner"] = tuners[0][1]["code"]
                step["non_tuner"] = sorted(v["code"] for _s, v in non)
            if mix:
                step["approx"] = ["mix_procedure_filters"]
            yield ns, step


def _xyz_combos(state, facts, target_code, fact, proc, tdb, rank):
    min_m = max(1, int(proc.get("min_materials") or 2))
    max_m = proc.get("max_materials")
    filt = proc.get("material_filter")
    cands = [(seq, v) for seq, v in field_entries_for(state)
             if v["level"] == rank and v.get("has_level", True) and
             _filter_ok(_db(facts, v["code"]), filt, tdb, entry=v)]
    if len(cands) < min_m:
        return
    k = min(min_m, len(cands))
    if max_m is not None and k > int(max_m):
        return
    for combo in itertools.combinations(cands, k):
        if not can_extra_summon(state, facts, target_code):
            continue
        ns = clone(state)
        if ns["extra"][target_code] <= 0:
            continue
        ns["extra"][target_code] -= 1
        if ns["extra"][target_code] == 0:
            del ns["extra"][target_code]
        mats = []
        for seq, v in combo:
            mat = ns["field"].pop(seq)
            mats.append(mat["code"])
        nc = bool(fact.get("center_required_effects"))
        zone = place_field(ns, target_code, rank, need_center=nc,
                           avoid_center=not nc, allow_emz=True,
                           materials=sorted(mats), has_level=False)
        if zone is None:
            continue
        step = {"op": "xyz", "target": target_code,
                "materials": sorted(mats), "zone": zone}
        if proc.get("unknown"):
            step["approx"] = list(proc["unknown"])
        yield ns, step


def extra_summon_ops(state, facts):
    for target_code in _extra_codes(state, facts, "synchro"):
        info = _extra_factor(facts, target_code)
        if not info:
            continue
        fact, proc, tdb, lv = info
        yield from _synchro_combos(state, facts, target_code, fact, proc, tdb, lv)
    for target_code in _extra_codes(state, facts, "xyz"):
        info = _extra_factor(facts, target_code)
        if not info:
            continue
        fact, proc, tdb, lv = info
        yield from _xyz_combos(state, facts, target_code, fact, proc, tdb, lv)
    for target_code in _extra_codes(state, facts, "link"):
        info = _extra_factor(facts, target_code)
        if not info:
            continue
        fact, proc, tdb, lv = info
        yield from link_combos(state, facts, target_code, fact, proc, tdb, lv)
