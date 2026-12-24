"""Build normalized R23 effect specs from R12 index + raw V2 metadata."""
import json
import re
import sqlite3
import threading
from functools import lru_cache

from . import paths, identity as ID, materials as MAT
from . import effect_util as U, effect_req as REQ, effect_supply as SUP
from . import v2_extra as V2X

_LOCK = threading.Lock()
_CONN = {}
_MEM = {}

TRIGGER_KINDS = {"trigger_optional", "trigger_forced", "trigger"}
ACTIVE_KINDS = {"activate", "ignition", "quick"}
PASSIVE_KINDS = {"field", "continuous", "single"}
_EVENT_CHAIN = {"CHAINING", "CHAIN_SOLVING", "CHAIN_SOLVED",
                "CHAIN_NEGATED", "CHAIN_DISABLED", "CHAIN_UNCHAINED"}
_RXN_WORDS = ("对方把", "对方的", "对方发动", "对方怪兽", "受到攻击",
              "被战斗", "战斗破坏", "伤害计算", "连锁")


def _idx_conn():
    if "idx" not in _CONN:
        _CONN["idx"] = sqlite3.connect(
            f"file:{paths.V2_INDEX_DB}?mode=ro", uri=True)
    return _CONN["idx"]


def _index_card(cid):
    row = _idx_conn().execute(
        "select json from card where card_id=?", (int(cid),)).fetchone()
    return json.loads(row[0]) if row else None


def _clean_events(vals):
    out = []
    for x in vals or ():
        if not isinstance(x, str):
            continue
        nm = x.replace("EVENT_", "")
        if nm and nm not in out:
            out.append(nm)
    return out


def _subject_self(desc, events):
    d = desc or ""
    if re.search(r"(这张卡|此卡)\s*(?:召唤[·、/]?特殊召唤|召唤|特殊召唤|"
                 r"反转召唤)\s*(?:成功|的场合|时)", d):
        return True
    if re.search(r"(这张卡|此卡)(?:被)?(?:送去墓地|被破坏|离开|除外|回到|"
                 r"加入手卡|作为|成为)", d):
        return True
    if re.search(r"(这张卡|此卡)(?:召唤|特殊召唤)[^。，,]{0,6}时", d):
        return True
    if any(e in ("TO_GRAVE", "DESTROYED", "LEAVE_FIELD", "REMOVE",
                 "TO_HAND") for e in events) and \
            re.search(r"(这张卡|此卡)[^。]{0,16}(送去墓地|被破坏|离开|除外|"
                      r"回到|加入)", d):
        return True
    return False


def _mentions_other(desc):
    d = desc or ""
    return bool(re.search(r"对方(把|发动|怪兽|的|场上|墓地|效果)", d) or
                "对方回合" in d or "连锁" in d)


def _text_trigger_filter(desc, ident):
    """Fallback trigger filter when V2 has no condition fn."""
    d = desc or ""
    m = re.search(r"自己场上有([^，。]{1,30}?)怪兽(?:召唤|特殊召唤)", d)
    if not m:
        return None
    seg = m.group(1)
    f = {"type_groups": [{"mask": ID.TYPE_MONSTER,
                          "names": ["TYPE_MONSTER"], "all": False}],
         "race_groups": [], "attr_groups": [], "setcards": [], "codes": [],
         "not_codes": [], "negated": []}
    for q in re.findall(r"「([^」]+)」", seg):
        sc = MAT._arch_to_sc(q)
        if sc is not None:
            f["setcards"].append(sc)
    for k, en in MAT._ATTR_WORDS.items():
        if k + "属性" in seg:
            f["attr_groups"].append({"names": ["ATTRIBUTE_" + en],
                                     "bits": MAT._ATTR_NAME_TO_ID[en]})
    for k, en in MAT._RACE_WORDS.items():
        if k + "族" in seg:
            f["race_groups"].append({"names": ["RACE_" + en],
                                     "bits": MAT._RACE_NAME_TO_ID[en]})
    if not (f["setcards"] or f["attr_groups"] or f["race_groups"]):
        if "怪兽" in seg:
            return {"filter": f, "exclude_self": True}
        return None
    return {"filter": f, "exclude_self": True}


def _hopt(eff, ident):
    lim = eff.get("count_limit")
    if lim is None:
        return None, None
    grp = eff.get("count_limit_group")
    if grp is not None:
        return int(lim), "g:%s" % grp
    desc = ident.get("desc") or ""
    flags = ident.get("flags") or {}
    if "这个卡名的卡" in desc or flags.get("spell") or flags.get("trap"):
        return int(lim), "g:%s" % ident["code"]
    return int(lim), "c:%s:%s" % (ident["code"], eff.get("effect_id"))


def _lock_parent(cid, le, all_effects):
    if "@" not in le and "#" not in le:
        return le
    suffix = le.split("@")[-1] if "@" in le else le.split("#")[-1]
    for eff in all_effects:
        for h in (eff.get("handlers") or {}).values():
            if isinstance(h, str) and h.split(".")[-1] == suffix:
                return eff.get("effect_id")
    base = le.split("@")[0].split("#")[0]
    return base


def _attached_locks(cid, eff, ident, all_effects):
    out = []
    eid = eff.get("effect_id") or ""
    for lk in V2X.locks(cid):
        le = lk.get("effect") or ""
        parent = _lock_parent(cid, le, all_effects)
        is_child = "@" in le or "#" in le
        static = (not is_child) and not lk.get("turn")
        if static:
            if le != eid:
                continue
            resolved = False
        else:
            if parent != eid:
                continue
            resolved = True
        out.append({
            "card": int(cid), "effect": le, "kind": lk.get("kind"),
            "code": lk.get("code"), "fn_name": lk.get("fn_name"),
            "fn": lk.get("fn"),
            "turn": bool(lk.get("turn")), "serial": bool(lk.get("serial")),
            "span": lk.get("span"), "owner_effect": eid,
            "resolved_on_action": resolved,
        })
    return out


def _static_condition_demands(eff, meta, demands):
    # static field effects may require e.g. another archetype monster on field
    if eff.get("kind") not in PASSIVE_KINDS:
        return
    return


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


def _rx_hint(desc):
    d = desc or ""
    for w in ("对方把", "对方发动", "受到攻击", "被战斗", "伤害计算", "对方回合",
              "连锁"):
        if w in d:
            return w
    return "反应窗口"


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
