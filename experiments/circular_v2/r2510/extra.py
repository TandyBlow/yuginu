"""Extra-deck summon procedures and material combination solver."""
import itertools
import json
import re
import sqlite3
from collections import Counter
from functools import lru_cache

from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r251 import procedures as PR

from . import paths as P, semantics as SM, state as ST
from .extra_rules import (DESC_ATTR, DESC_RACE, PROC_KINDS, _desc_link_req,
                          _link_rating_combos)
from .extra_link import (_alt_filters, _desc_req_ok, _name_to_cids,
                         _setname_codes, material_ok_desc, material_ok_raw,
                         parse_link_desc)
from .extra_fusion import (_constraint_ok, _enrich_fusion_parts,
                           _fusion_desc_constraints, _part_combos,
                           material_ok)



def _norm_owner(z): return str(z or "").upper()




def _avail_entities(st, zones, pool):
    out = []
    for z in zones:
        zn = ST.ZONE_NAMES.get(_norm_owner(z), str(z).lower())
        for cid, n in st[zn].items():
            for _ in range(int(n)):
                out.append({"cid": int(cid), "zone": zn})
        for ent in st["symbolic"][zn]:
            out.append({"cid": None, "sym": ent, "zone": zn,
                        "filter": ent.get("filter") or {}})
    return out








@lru_cache(maxsize=None)
def summon_blocked(cid):
    desc = C.meta(int(cid)).get("desc") or ""
    if "连接召唤若非" in desc or "特殊召唤若非" in desc:
        return "summon_procedure_condition"
    if "灵摆区域" in desc and "指示物" in desc and \
            ("连接召唤" in desc or "特殊召唤" in desc):
        return "pendulum_counter_condition"
    if "这张卡不能特殊召唤" in desc and "不用" not in desc:
        return "cannot_special_summon"
    return None


def procedure_combos(pool, target, st, zones, cap=24):
    """All legal material combos for target from current state zones."""
    if summon_blocked(target):
        return []
    spec = PR.procedure(int(target))
    kind = spec.get("kind")
    ents = _avail_entities(st, zones, pool)
    for e in ents:
        e["level"] = C.level(e["cid"]) if e.get("cid") is not None else 0
        e["is_link"] = bool(e.get("cid") is not None and
                            (C.type_bits(e["cid"]) & C.TYPE_LINK))
        e["ref"] = e
    if kind == "xyz":
        lv, cnt = spec.get("level"), spec.get("count")
        if not isinstance(lv, int) or not isinstance(cnt, int):
            return []
        cands = [e for e in ents if e["cid"] is not None and
                 C.level(e["cid"]) == lv and pool.matches(e["cid"],
                                                          spec.get("filter") or {})]
        out = []
        for combo in itertools.combinations(range(len(cands)), cnt):
            ms = [cands[i]["ref"] for i in combo]
            out.append(ms)
            if len(out) >= cap:
                break
        return out
    if kind == "link":
        rating = C.level(target)
        mn = spec.get("min") or 1
        mx = spec.get("max") or rating or mn
        filt = spec.get("filter") or {}
        cands = [e for e in ents if not filt or material_ok(pool, e, {"filter": filt})]
        req = _desc_link_req(target)
        dreq = parse_link_desc(target)
        if dreq and dreq.get("blocked"):
            return []
        return _link_rating_combos(pool, cands, rating, mn, mx, req,
                                   desc_req=dreq, cap=cap)
    if kind == "synchro":
        lv = C.level(target)
        f_t = spec.get("filter") or {}
        f_n = spec.get("non_tuner_filter") or {}
        nmin = int(spec.get("non_tuner_min") or 1)
        tuners = [e for e in ents if e["cid"] is not None and
                  C.is_tuner(e["cid"]) and material_ok(pool, e, {"filter": f_t})]
        non = [e for e in ents if e["cid"] is not None and
               not C.is_tuner(e["cid"]) and material_ok(pool, e, {"filter": f_n})]
        out = []
        for t in tuners:
            for k in range(nmin, min(len(non), 4) + 1):
                for combo in itertools.combinations(range(len(non)), k):
                    chosen = [non[i] for i in combo]
                    if C.level(t["cid"]) + sum(C.level(x["cid"])
                                               for x in chosen) == lv:
                        out.append([t["ref"]] + [x["ref"] for x in chosen])
                        if len(out) >= cap:
                            return out
        return out
    if kind in ("fusion", "contact_fusion"):
        if kind == "contact_fusion":
            zones = ["FIELD", "SZONE", "HAND"]
            ents = _avail_entities(st, zones, pool)
            eqs = ((st.get("flags") or {}).get("equips") or [])
            for e in ents:
                cid = e.get("cid")
                e["level"] = C.level(cid) if cid is not None else 0
                e["is_link"] = bool(cid is not None and
                                    (C.type_bits(cid) & C.TYPE_LINK))
                if cid is not None and e.get("zone") == "field":
                    e["equipped_with_monster"] = any(
                        int(q.get("target")) == int(cid) and
                        int(st["szone"].get(int(q.get("equip")), 0)) > 0 and
                        C.is_monster(int(q.get("equip"))) for q in eqs)
                e["ref"] = e
        parts = _enrich_fusion_parts(target, spec.get("parts") or [])
        if not parts:
            return []
        res = _part_combos(pool, ents, parts, allow_same=bool(
            spec.get("allow_same", True)), cap=cap)
        cons = _fusion_desc_constraints(target)
        if cons:
            res = [r for r in res if _constraint_ok(pool, r, cons)]
        return res[:cap]
    return []








def fusion_targets(pool, flt, cap=None):
    return pool.query(flt or {}, zone="EXTRA", cap=cap)


def extra_targets_for_effect(pool, act, cap=None):
    fus = act.get("fusion")
    if not fus:
        return []
    return pool.query(fus.get("target_filter") or {}, zone="EXTRA", cap=cap)


def extra_index(pool):
    from collections import defaultdict
    idx = defaultdict(list)
    for cid in pool.extra:
        spec = PR.procedure(cid)
        kind = spec.get("kind")
        if kind in PROC_KINDS:
            idx[kind].append((cid, spec))
    return idx


def combo_refs_for_fusion_effect(pool, st, act, target, cap=24):
    fus = act.get("fusion") or {}
    zones = fus.get("material_zones") or ["HAND", "FIELD"]
    return procedure_combos(pool, target, st, zones, cap=cap)


def consume_materials(st, refs):
    for ref in refs:
        if ref is None:
            continue
        if isinstance(ref, dict) and ref.get("cid") is not None:
            if not ST.consume(st, ref["zone"], ref["cid"], 1):
                return False
        else:
            ent = ref.get("sym") if isinstance(ref, dict) else None
            if ent is None:
                return False
            z = ref.get("zone") or "hand"
            syms = st["symbolic"][z]
            try:
                syms.remove(ent)
            except ValueError:
                return False
    return True
