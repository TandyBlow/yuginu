"""Build normalized R23 effect specs from R12 index + raw V2 metadata."""
import json
import re
import sqlite3
import threading
from functools import lru_cache

from . import paths, identity as ID, materials as MAT
from . import effect_util as U, effect_req as REQ, effect_supply as SUP
from . import v2_extra as V2X
from .effect_parse_data import (_CONN, _EVENT_CHAIN, _LOCK, _MEM,
                                _RXN_WORDS, ACTIVE_KINDS, PASSIVE_KINDS,
                                TRIGGER_KINDS, _attached_locks,
                                _clean_events, _hopt, _idx_conn, _index_card,
                                _lock_parent, _mentions_other, _subject_self,
                                _text_trigger_filter)


def _rx_hint(desc):
    d = desc or ""
    for w in ("对方把", "对方发动", "受到攻击", "被战斗", "伤害计算", "对方回合",
              "连锁"):
        if w in d:
            return w
    return "反应窗口"


def parse_effect(ident, eff, cid, all_effects=None):
    eid = eff.get("effect_id") or "?"
    kind = eff.get("kind") or "other"
    meta = REQ.classify_requirements(eff)
    meta["self_locs"] = meta["self_locs"] or []
    supplies_res = SUP.build_supplies(
        ident, eff, meta, cid, V2X.procedures(cid))
    supplies = supplies_res["supplies"]
    used = supplies_res["used_exists"]
    dem_res = REQ.build_demands(ident, eff, meta, used, supplies)
    demands = dem_res["demands"]
    conditions = list(dem_res["conditions"])
    unmodeled = list(dem_res["unmodeled"]) + list(supplies_res["unmodeled"])
    if "融合素材" in (ident.get("desc") or "") and any(
            s.get("kind") == "summon" and "extra" in (s.get("zones") or [])
            for s in supplies):
        supplies = []
        unmodeled.append({"kind": "fusion_summon_materials_unmodeled"})
    desc0 = ident.get("desc") or ""
    if any(w in desc0 for w in ("选择1个", "选1个", "以下效果选择")) and any(
            s.get("kind") in ("search", "draw", "to_hand") for s in supplies):
        demands = [d for d in demands
                   if d.get("kind") not in ("target_zone", "have_zone")]
    events = _clean_events(
        [r.get("event") or r.get("raw_event") for r in meta["events"]] +
        [e for e in (eff.get("event_codes") or ()) if isinstance(e, str)])
    # trigger-specific requirements
    trigger_like = kind in TRIGGER_KINDS
    if not trigger_like:
        events = []
    zones = U.effect_zones(ident, kind, meta["self_locs"],
                           eff.get("ranges") or [], ident.get("desc") or "")
    if any(s.get("kind") == "self_summon" for s in supplies) and             "hand" in zones and ("给人观看" in desc0 or "给对方观看" in desc0)             and "这张卡从手卡特殊召唤" in desc0:
        seg = desc0.split("给人观看")[0].split("给对方观看")[0]
        flt = SUP._parse_scope(seg)
        if flt:
            demands = [d for d in demands
                       if not (d.get("kind") == "have_zone" and
                               set(d.get("zones") or []) & {"hand"} and
                               U.filter_sig(d.get("filter") or {}) ==
                               U.filter_sig(flt))]
            demands.append({"kind": "have_zone", "zones": ["hand"],
                            "owner": "self", "filter": flt,
                            "min_count": 1, "consume": False,
                            "exclude_self": True,
                            "condition": "reveal_in_hand"})
        trigger_like = False
        events = []
        kind = "activate"
    has_self_summon = any(s["kind"] == "self_summon" for s in supplies)
    active = kind in ACTIVE_KINDS or (has_self_summon and kind in
                                      PASSIVE_KINDS)
    passive = kind in PASSIVE_KINDS and not has_self_summon and \
        not trigger_like
    node_id = eff.get("node_id") or eid
    cond_info = None
    if trigger_like or kind == "quick":
        cond_info = V2X.trigger_condition(cid, eid) or \
            V2X.trigger_condition(cid, node_id)
    cond_name = cond_info.get("fn_name") if cond_info else None
    trig_sum = V2X.trigger_summary(cid, node_id) if trigger_like else None
    trigger_filter = trig_sum.get("filter") if trig_sum else None
    trigger_exclude_self = bool(trig_sum.get("exclude_self")) if trig_sum \
        else False
    trigger_min_count = int(trig_sum.get("min_count") or 1) if trig_sum else 1
    subject_self = _subject_self(ident.get("desc"), events)
    if trigger_like and subject_self and "TO_GRAVE" in events and \
            "墓地" in (ident.get("desc") or ""):
        zones = ["grave"]
    if trigger_like and not cond_name and not subject_self:
        tf = _text_trigger_filter(ident.get("desc"), ident)
        if tf:
            trigger_filter = tf["filter"]
            trigger_exclude_self = tf.get("exclude_self", True)
            conditions.append({"kind": "trigger_event_filter",
                               "filter": tf["filter"],
                               "exclude_self": tf.get("exclude_self", True)})
    if any(c.get("kind") == "requires_chain" for c in conditions) or \
            any(e in _EVENT_CHAIN for e in events):
        conditions.append({"kind": "reaction_window", "reason": "chain",
                           "text": _rx_hint(ident.get("desc"))})
    if any(e in ("ATTACK_ANNOUNCE", "BATTLE_START", "BE_BATTLE_TARGET",
                 "DAMAGE_STEP_START", "DAMAGE_CALCULATING") for e in events):
        conditions.append({"kind": "reaction_window", "reason": "battle",
                           "text": _rx_hint(ident.get("desc"))})
    # fallback: hand-attribute reveal cost not captured by the R12 index
    has_hand_demand = any(
        (d.get("kind") in ("target_zone", "have_zone", "consume_zone") and
         "hand" in (d.get("zones") or [])) or
        (d.get("kind") == "cost_any" and any(
            "hand" in (a.get("zones") or [])
            for a in (d.get("alternatives") or [])))
        for d in demands)
    if (active or kind == "quick") and not has_hand_demand:
        hint = V2X.cost_attribute_hints(cid, node_id)
        if hint:
            demands.append({
                "kind": "have_zone", "zones": ["hand"], "owner": "self",
                "filter": {"type_groups": [], "race_groups": [],
                           "attr_groups": [{"names": hint["attrs"],
                                            "bits": hint["bits"]}],
                           "setcards": [], "codes": [], "not_codes": [],
                           "negated": [], "level_min": None,
                           "level_max": None, "level_eq": None,
                           "rank_min": None, "rank_max": None,
                           "rank_eq": None, "link_min": None,
                           "link_max": None, "link_eq": None,
                           "tuner": None, "faceup": None,
                           "locations": [], "abilities": [], "raw": []},
                "min_count": hint["min_count"], "consume": False,
                "condition": "cost_attribute_reveal",
                "source": hint["source"], "exclude_self": False})
            demands = REQ._merge_demands(demands)
    hlim, hkey = _hopt(eff, ident)
    locks = _attached_locks(cid, eff, ident, all_effects or [])
    trap_activation = U.is_trap_activation(ident, kind)
    needs_set = bool(any(d.get("kind") == "trap_ready" for d in demands))
    is_venv = ident.get("overlay")
    spec = {
        "card": int(cid), "eid": eid, "kind": kind,
        "types": eff.get("types") or [], "ranges": eff.get("ranges") or [],
        "categories": eff.get("categories") or [],
        "count_limit": hlim, "hopt_key": hkey,
        "mandatory": bool(eff.get("mandatory")),
        "zones": zones, "trigger_events": events,
        "trigger_subject_self": subject_self,
        "trigger_cond_name": cond_name,
        "trigger_filter": trigger_filter,
        "trigger_exclude_self": trigger_exclude_self,
        "trigger_min_count": trigger_min_count,
        "active": active, "passive": passive, "trigger_like": trigger_like,
        "trap_activation": trap_activation, "needs_prior_set": needs_set,
        "demands": demands, "conditions": conditions,
        "supplies": supplies, "locks": locks,
        "capabilities": supplies_res["caps"],
        "unmodeled": unmodeled,
        "status": "ok" if not unmodeled else "partial",
        "spans": sorted({x for x in [eff.get("span")]
                         + [d.get("span") for d in demands
                            if d.get("span")] if x is not None}),
        "desc_idx": eff.get("desc_idx"),
        "source": {"index": "r12:index_v2", "v2_path": "script/c%d.lua" % cid,
                   "effect_node": eff.get("node_id") or eid,
                   "virtual": bool(is_venv)},
    }
    return spec
