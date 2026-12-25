"""Build normalized R23 effect specs from R12 index + raw V2 metadata."""
import json
import re
import sqlite3
import threading
from functools import lru_cache

from . import paths, identity as ID, materials as MAT
from . import effect_util as U, effect_req as REQ, effect_supply as SUP
from . import v2_extra as V2X
from .effect_parse_data import (_CONN, _EVENT_CHAIN, _LOCK, _MEM, _RXN_WORDS,
                                ACTIVE_KINDS, PASSIVE_KINDS, TRIGGER_KINDS,
                                _attached_locks, _clean_events, _hopt,
                                _idx_conn, _index_card, _lock_parent,
                                _mentions_other, _static_condition_demands,
                                _subject_self, _text_trigger_filter)
from .effect_parse_parse import _rx_hint, parse_effect


def _sup_sig(eff):
    out = []
    for s in eff.get("supplies") or ():
        out.append((s.get("kind"), U.filter_sig(s.get("filter")),
                    tuple(s.get("zones") or ()), s.get("type")))
    return tuple(sorted(out))


def _inherit_trigger_conditions(effects):
    for eff in effects:
        if not eff.get("trigger_like") or eff.get("trigger_cond_name") or \
                eff.get("trigger_subject_self") or eff.get("trigger_filter"):
            continue
        sig = _sup_sig(eff)
        if not sig:
            continue
        for other in effects:
            if other is eff or not other.get("trigger_cond_name") or \
                    not other.get("trigger_like"):
                continue
            if _sup_sig(other) != sig:
                continue
            eff["trigger_cond_name"] = other.get("trigger_cond_name")
            eff["trigger_filter"] = other.get("trigger_filter")
            eff["trigger_exclude_self"] = other.get(
                "trigger_exclude_self", False)
            eff["trigger_min_count"] = other.get("trigger_min_count", 1)
            eff["trigger_cond_inherited_from"] = other.get("eid")
            break


@lru_cache(maxsize=8192)
def _card_semantics_cached(cid):
    vbase = ID.virtual_base(cid)
    src_cid = vbase or cid
    ident = ID.identity(cid)
    card = _index_card(src_cid)
    alias = ident.get("alias") if isinstance(ident, dict) else None
    if card is None and alias and int(alias) != int(src_cid):
        card = _index_card(int(alias))
        if card is not None:
            src_cid = int(alias)
    effects = []
    if card:
        raws = card.get("effects") or []
        for eff in raws:
            try:
                effects.append(parse_effect(ident, eff, src_cid, raws))
            except Exception as exc:  # keep unmodeled card visible
                effects.append({
                    "card": int(cid), "eid": eff.get("effect_id") or "?",
                    "kind": eff.get("kind") or "other", "zones": [],
                    "active": False, "passive": False, "trigger_like": False,
                    "trigger_events": [], "demands": [], "conditions": [],
                    "supplies": [], "locks": [], "unmodeled": [
                        {"kind": "parse_error", "detail": str(exc)}],
                    "status": "partial", "spans": [],
                    "source": {"index": "r12:index_v2", "error": str(exc)}})
    effects = [e for e in effects if "@" not in e.get("eid", "")
               and "#" not in e.get("eid", "")]
    _inherit_trigger_conditions(effects)
    mats = MAT.parse_materials(cid, ident)
    if vbase:
        for e in effects:
            e["card"] = int(cid)
    return {"identity": ident, "effects": effects, "materials": mats,
            "indexed": card is not None,
            "v2_present": bool(_v2_present(src_cid)),
            "procedures": V2X.procedures(src_cid),
            "all_locks": _compact_locks(src_cid)}


def _v2_present(cid):
    try:
        row = _CONN.get("v2") or sqlite3.connect(
            f"file:{paths.V2_SCRIPT_DB}?mode=ro", uri=True)
        _CONN["v2"] = row
        return row.execute("select 1 from v2_script where path=?",
                           (f"script/c{int(cid)}.lua",)).fetchone() is not None
    except Exception:
        return False


def _compact_locks(cid):
    out = []
    for lk in V2X.locks(cid):
        out.append({k: lk.get(k) for k in
                    ("card", "effect", "kind", "code", "fn_name", "turn",
                     "serial", "span", "target_range")})
    return out


def card_semantics(cid):
    return _card_semantics_cached(int(cid))


def strip_runtime(obj):
    """Remove AST/runtime-only fields before JSON export."""
    if isinstance(obj, dict):
        return {k: strip_runtime(v) for k, v in obj.items()
                if k != "fn" and not str(k).startswith("_")}
    if isinstance(obj, list):
        return [strip_runtime(x) for x in obj]
    return obj


def summary_card(cid):
    cs = card_semantics(cid)
    return {
        "card": int(cid), "name": cs["identity"].get("name"),
        "identity": cs["identity"], "indexed": cs["indexed"],
        "n_effects": len(cs["effects"]),
        "effects": [{k: v for k, v in e.items() if k not in ("source",)}
                    for e in cs["effects"]],
        "materials": cs["materials"],
    }
