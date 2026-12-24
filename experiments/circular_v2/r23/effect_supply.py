"""Normalize R12 op/capability atoms into R23 supply records."""
import re

from . import effect_util as U

ACTION_KINDS = {"search", "to_hand", "special_summon", "send_to_grave",
                "draw", "damage", "create_token", "destroy", "banish",
                "to_deck", "release", "recover", "set_szone", "place_field",
                "equip", "control_change", "control_swap", "discard",
                "change_position", "normal_summon", "overlay"}

_INTERACTION_CAPS = {"negate_activation", "negate_effect", "disable_effect",
                     "disable_card", "negate_related_chain", "negate_summon",
                     "negate_attack", "negate_activate", "unnegatable_summon"}
_UTILITY_CAPS = {"level_change", "attribute_change", "grant_effect",
                 "trap_from_hand", "extra_normal_summon", "trap_same_turn"}
_LOCK_CAPS = {"restrict_special_summon", "restrict_summon", "restrict_activate",
              "restrict_release", "restrict_flip_summon", "restrict_effect"}


_NAME_MAP = {}


def _code_by_name(name):
    if not _NAME_MAP:
        import sqlite3
        from . import paths
        con = sqlite3.connect("file:%s?mode=ro" % paths.CARD_DB, uri=True)
        try:
            for cid, nm in con.execute("select id,name from texts"):
                _NAME_MAP.setdefault(nm, int(cid))
        finally:
            con.close()
    return _NAME_MAP.get(name)


def _empty_filter():
    return {"type_groups": [], "race_groups": [], "attr_groups": [],
            "setcards": [], "codes": [], "not_codes": [], "negated": [],
            "level_min": None, "level_max": None, "level_eq": None,
            "rank_min": None, "rank_max": None, "rank_eq": None,
            "link_min": None, "link_max": None, "link_eq": None,
            "attack_min": None, "attack_max": None, "attack_eq": None,
            "defense_min": None, "defense_max": None, "defense_eq": None,
            "tuner": None, "faceup": None, "locations": [],
            "abilities": [], "raw": []}


def _parse_scope(seg):
    from . import identity as ID
    from . import materials as MAT
    f = _empty_filter()
    for q in re.findall(r"「([^」]+)」", seg):
        sc = MAT._arch_to_sc(q)
        if sc is not None:
            if sc not in f["setcards"]:
                f["setcards"].append(sc)
        else:
            c = _code_by_name(q)
            if c and c not in f["codes"]:
                f["codes"].append(c)
    # OR between archetype and exact name cannot be ANDed in filter
    if f["setcards"] and f["codes"]:
        f["codes"] = []
    words = seg
    tmask = 0
    if "融合怪兽" in words:
        tmask |= ID.TYPE_FUSION
    if "同调怪兽" in words:
        tmask |= ID.TYPE_SYNCHRO
    if "超量怪兽" in words:
        tmask |= ID.TYPE_XYZ
    if "连接怪兽" in words:
        tmask |= ID.TYPE_LINK
    if "仪式怪兽" in words or "仪式魔法" in words:
        tmask |= ID.TYPE_RITUAL
    if "效果怪兽" in words:
        tmask |= ID.TYPE_EFFECT
    if "通常怪兽" in words:
        tmask |= ID.TYPE_NORMAL
    if "调整以外" in words:
        f["tuner"] = False
    elif "调整" in words:
        f["tuner"] = True
    if tmask:
        f["type_groups"].append({"mask": tmask, "names": [], "all": False})
    if "魔法·陷阱" in words or "魔法陷阱" in words:
        f["type_groups"].append({"mask": ID.TYPE_SPELL | ID.TYPE_TRAP,
                                 "names": [], "all": False})
    elif "魔法" in words and "怪兽" not in words:
        f["type_groups"].append({"mask": ID.TYPE_SPELL, "names": [],
                                 "all": False})
    elif "陷阱" in words and "怪兽" not in words:
        f["type_groups"].append({"mask": ID.TYPE_TRAP, "names": [],
                                 "all": False})
    elif "怪兽" in words:
        f["type_groups"].append({"mask": ID.TYPE_MONSTER, "names": [],
                                 "all": False})
    for en, zh in sorted(ID.RACE_ZH.items(), key=lambda kv: -len(kv[1])):
        if zh in words:
            f["race_groups"].append({"bits": {v: k for k, v in
                                              ID.RACES.items()}[en],
                                     "names": ["RACE_" + en]})
            break
    for en, zh in ID.ATTR_ZH.items():
        if zh + "属性" in words:
            f["attr_groups"].append({"bits": {v: k for k, v in
                                              ID.ATTRS.items()}[en],
                                     "names": ["ATTRIBUTE_" + en]})
            break
    m = re.search(r"(\d+)星以下", words)
    if m:
        f["level_max"] = int(m.group(1))
    m = re.search(r"(\d+)星以上", words)
    if m:
        f["level_min"] = int(m.group(1))
    m = re.search(r"(\d+)星", words)
    if m and f["level_max"] is None and f["level_min"] is None:
        f["level_eq"] = int(m.group(1))
    m = re.search(r"攻击力\s*(\d+)\s*以下", words)
    if m:
        f["attack_max"] = int(m.group(1))
    m = re.search(r"攻击力\s*(\d+)\s*以上", words)
    if m:
        f["attack_min"] = int(m.group(1))
    if U.filter_empty(f):
        return None
    return f


def _merge_missing(dst, src):
    for key in ("type_groups", "race_groups", "attr_groups", "setcards",
                "codes"):
        if not dst.get(key) and src.get(key):
            dst[key] = src[key]
    if all(dst.get(k) is None for k in ("level_min", "level_max",
                                        "level_eq")) and \
            any(src.get(k) is not None for k in ("level_min", "level_max",
                                                 "level_eq")):
        for k in ("level_min", "level_max", "level_eq"):
            dst[k] = src.get(k)
    if dst.get("tuner") is None and src.get("tuner") is not None:
        dst["tuner"] = src["tuner"]
    if all(dst.get(k) is None for k in ("attack_min", "attack_max",
                                        "attack_eq")) and \
            any(src.get(k) is not None for k in ("attack_min", "attack_max",
                                                 "attack_eq")):
        for k in ("attack_min", "attack_max", "attack_eq"):
            dst[k] = src.get(k)


def _text_fallback(desc, kind, cid=None):
    if not desc:
        return None
    sents = [s.strip() for s in re.split(r"[。\n]", desc) if s.strip()]
    keys = {"search": ("加入手卡", "加入手牌"),
            "to_hand": ("加入手卡", "加入手牌"),
            "send_to_grave": ("送去墓地",),
            "summon": ("特殊召唤",),
            "set": ("盖放",),
            "place_field": ("放置", "放")}.get(kind, ())
    if not keys:
        return None
    cand = [s for s in sents if any(k in s for k in keys)]
    if not cand:
        return None
    if kind == "search":
        cand = [s for s in cand if "卡组" in s] or cand
    sent = cand[0]
    verb = {"search": "加入手卡|加入手牌", "to_hand": "加入手卡|加入手牌",
            "send_to_grave": "送去墓地", "summon": "特殊召唤",
            "set": "盖放", "place_field": "放置|放"}.get(kind,
                                                        "加入手卡|加入手牌")
    ms = list(re.finditer(r"(?:把|选|将)(.+)(?:%s)" % verb, sent))
    seg = ms[-1].group(1) if ms else sent
    flt = _parse_scope(seg)
    zones = []
    ms = re.search(r"从([^，。]{0,40}?)(?:把|选|将|加入|特殊召唤|送去墓地|"
                   r"盖放|放置)", sent)
    src = ms.group(1) if ms else sent
    if "额外卡组" in src:
        zones.append("extra")
    if "卡组" in src and "额外卡组" not in src:
        zones.append("deck")
    if "手卡" in src or "手牌" in src:
        zones.append("hand")
    if "墓地" in src:
        zones.append("grave")
    if "除外" in src:
        zones.append("removed")
    return {"filter": flt, "zones": zones or None, "segment": seg}


def _filter_key(op):
    f = (op.get("target") or {}).get("filter") or {}
    return U.filter_sig(f)


def _exists_for(meta, zones, filt, owner, roles=("target", "target_select",
                                                 None, "condition")):
    best, score = None, -1
    fk = U.filter_sig(filt)
    zs = set(zones or ())
    for ex in meta["exists"]:
        if ex.get("_used"):
            continue
        if ex["role"] not in roles and ex["role"] != "cost":
            continue
        s = 0
        ez = set(ex["zone"] or ())
        if zs and ez and (zs & ez):
            s += 3
        if fk and U.filter_sig(ex["filter"]) == fk:
            s += 4
        elif not fk and not U.filter_empty(ex["filter"]):
            s += 1
        if ex["role"] in ("target", "target_select"):
            s += 2
        if ex["role"] == "cost" and "cost" in roles:
            s += 1
        if ex["owner"] == owner:
            s += 1
        if s > score:
            best, score = ex, s
    return best if score > 0 else None


def _dedupe_ops(ops):
    out = []
    has_search = any(o.get("op") == "search" for o in ops)
    has_token = any(o.get("op") == "create_token" for o in ops)
    for o in ops:
        name = o.get("op")
        if name == "to_hand" and has_search:
            sf = (o.get("target") or {}).get("filter") or {}
            same = any(oo.get("op") == "search" and
                       ((oo.get("target") or {}).get("filter") or {}) == sf
                       for oo in ops)
            if same:
                continue
        if name == "special_summon" and has_token:
            f = (o.get("target") or {}).get("filter") or {}
            call = (o.get("target") or {}).get("call") or ""
            if not f and call in ("SpecialSummonStep", "SpecialSummonComplete",
                                  "SpecialSummon"):
                continue
        if any(x.get("op") == name and _filter_key(x) == _filter_key(o)
               and x.get("span") == o.get("span") for x in out):
            continue
        out.append(o)
    return out


def _alt_group(ident, eff, ops):
    desc = ident.get("desc") or ""
    if len(ops) <= 1:
        return None
    if any(w in desc for w in ("选择1个", "选1个", "其中1个", "以下效果",
                               "●", "或者")) or "或" in desc:
        return "alt:%s" % eff.get("effect_id")
    return None


def build_supplies(ident, eff, meta, cid, v2_procs=None):
    supplies, unmodeled = [], []
    desc = ident.get("desc") or ""
    kind = eff.get("kind") or ""
    fresh_meta = {"exists": [dict(x) for x in meta["exists"]],
                  "cost_atoms": meta["cost_atoms"]}
    for x in fresh_meta["exists"]:
        x["_used"] = False
    used = set()
    provisions = eff.get("provisions") or []
    ops = _dedupe_ops([p for p in provisions if p.get("kind") == "op"])
    caps = [p for p in provisions if p.get("kind") == "capability"]
    alt = _alt_group(ident, eff, ops)
    seen_supply = set()

    def add(sup):
        key = (sup["kind"], str(sup.get("filter")), tuple(sup.get("zones") or ()),
               sup.get("owner"), sup.get("count"), sup.get("alt"))
        if key in seen_supply:
            return
        seen_supply.add(key)
        supplies.append(sup)

    def mark(ex):
        if ex is not None:
            ex["_used"] = True
            used.add(ex["i"])

    for o in ops:
        name = o.get("op")
        tgt = o.get("target") or {}
        f = tgt.get("filter") or {}
        raw_owner = tgt.get("owner") or o.get("controller")
        if raw_owner in ("target", "any", "unknown"):
            owner = "any"
        elif raw_owner is None:
            owner = "any" if name in ("special_summon", "destroy", "banish",
                                      "to_deck") else "self"
        else:
            owner = U.norm_owner(raw_owner, "self")
        locs = U.zones_from(tgt.get("locations"))
        fromz = U.zones_from(o.get("from"))
        zones = locs or fromz
        custom_alt = alt if name not in ("special_summon", "draw") else alt
        if name == "search":
            ex = _exists_for(fresh_meta, zones or ["deck"], f, owner)
            zz = zones or (ex["zone"] if ex else []) or ["deck"]
            if ex and not zones:
                zz = ex["zone"]
            if ex and U.filter_empty(f):
                f = ex["filter"]
            mark(ex)
            add({"kind": "search", "filter": f, "zones": zz or ["deck"],
                 "owner": owner, "count": max(1, int(tgt.get("min_count") or 1)),
                 "alt": custom_alt, "to": "hand"})
        elif name == "to_hand":
            ex = _exists_for(fresh_meta, zones, f, owner)
            zz = zones or (ex["zone"] if ex else []) or ["grave"]
            if ex and U.filter_empty(f):
                f = ex["filter"]
            mark(ex)
            k = "search" if "deck" in zz else "to_hand"
            add({"kind": k, "filter": f, "zones": zz, "owner": owner,
                 "count": max(1, int(tgt.get("min_count") or 1)),
                 "alt": custom_alt, "to": "hand"})
        elif name == "special_summon":
            self_summon = bool(tgt.get("self_card")) or (
                tgt.get("call") == "handler" and owner == "self")
            if self_summon:
                add({"kind": "self_summon", "filter": {}, "owner": "self",
                     "count": 1, "alt": None, "from_self": True,
                     "activation_zones": U.zones_from(
                         meta.get("self_locs") or []) or
                     [z for z in (eff.get("ranges") or [])]})
                continue
            ex = _exists_for(fresh_meta, zones, f, owner)
            zz = zones or (ex["zone"] if ex else []) or ["hand", "deck", "grave"]
            if ex and U.filter_empty(f):
                f = ex["filter"]
            mark(ex)
            cnt = 1
            if "最多" in desc or "只以上" in desc:
                cnt = max(1, U.text_max_count(desc, 1))
            add({"kind": "summon", "filter": f, "zones": zz, "owner": owner,
                 "count": cnt, "alt": custom_alt, "to": "mzone",
                 "text": desc[:120]})
        elif name == "create_token":
            cnt = U.text_max_count(desc, 1)
            add({"kind": "tokens", "filter": {}, "owner": "self",
                 "count": cnt, "alt": custom_alt, "to": "mzone"})
        elif name == "send_to_grave":
            ex = _exists_for(fresh_meta, zones, f, owner)
            zz = zones or (ex["zone"] if ex else []) or ["deck", "hand", "mzone"]
            if ex and U.filter_empty(f):
                f = ex["filter"]
            mark(ex)
            cnt = 1
            if "最多" in desc:
                cnt = max(1, U.text_max_count(desc, 1))
            add({"kind": "send_to_grave", "filter": f, "zones": zz,
                 "owner": owner, "count": cnt, "alt": custom_alt,
                 "to": "grave"})
        elif name == "draw":
            cnt = 1
            m = re.search(r"抽\s*(\d+)\s*张", desc)
            if m:
                cnt = int(m.group(1))
            add({"kind": "draw", "count": cnt, "random": True,
                 "owner": "self", "zones": [], "filter": {},
                 "alt": custom_alt})
        elif name == "damage":
            add({"kind": "damage", "value": U.text_damage(desc),
                 "owner": "opp", "zones": [], "filter": {},
                 "alt": custom_alt})
        elif name == "destroy":
            ex = _exists_for(fresh_meta, zones, f, owner)
            zz = zones or (ex["zone"] if ex else []) or ["mzone", "szone"]
            if ex and U.filter_empty(f):
                f = ex["filter"]
            mark(ex)
            cnt = U.text_max_count(desc, 1) if "最多" in desc else 1
            add({"kind": "destroy", "filter": f, "zones": zz,
                 "owner": owner if owner != "self" else "any",
                 "count": cnt, "alt": custom_alt})
        elif name == "banish":
            ex = _exists_for(fresh_meta, zones, f, owner)
            zz = zones or (ex["zone"] if ex else []) or ["mzone", "szone"]
            if ex and U.filter_empty(f):
                f = ex["filter"]
            mark(ex)
            add({"kind": "banish", "filter": f, "zones": zz, "owner": owner,
                 "count": 1, "alt": custom_alt, "to": "removed"})
        elif name == "to_deck":
            ex = _exists_for(fresh_meta, zones, f, owner)
            zz = zones or (ex["zone"] if ex else []) or ["mzone", "hand", "grave"]
            if ex and U.filter_empty(f):
                f = ex["filter"]
            mark(ex)
            add({"kind": "to_deck", "filter": f, "zones": zz, "owner": owner,
                 "count": 1, "alt": custom_alt, "to": "deck"})
        elif name == "release":
            add({"kind": "release", "filter": f, "zones": ["mzone"],
                 "owner": "self", "count": 1, "alt": custom_alt})
        elif name == "recover":
            m = re.search(r"回复\s*(\d+)", desc)
            add({"kind": "recover", "value": int(m.group(1)) if m else None,
                 "owner": "self", "filter": {}, "zones": [], "alt": custom_alt})
        elif name == "set_szone":
            ex = _exists_for(fresh_meta, zones, f, owner)
            zz = zones or (ex["zone"] if ex else []) or ["hand", "deck"]
            if ex and U.filter_empty(f):
                f = ex["filter"]
            mark(ex)
            same_turn = any(w in desc for w in (
                "盖放的回合也能发动", "在盖放的回合也能发动",
                "在盖放的回合发动", "盖放的回合发动"))
            add({"kind": "set", "filter": f, "zones": zz, "owner": owner,
                 "count": 1, "alt": custom_alt, "same_turn": same_turn,
                 "to": "szone"})
        elif name == "place_field":
            ex = _exists_for(fresh_meta, zones, f, owner)
            zz = zones or (ex["zone"] if ex else []) or ["hand", "deck"]
            if ex and U.filter_empty(f):
                f = ex["filter"]
            mark(ex)
            add({"kind": "place_field", "filter": f, "zones": zz,
                 "owner": owner, "count": 1, "alt": custom_alt,
                 "to": "fzone"})
        elif name == "equip":
            ex = _exists_for(fresh_meta, zones, f, owner)
            zz = zones or (ex["zone"] if ex else []) or ["hand", "deck"]
            if ex and U.filter_empty(f):
                f = ex["filter"]
            mark(ex)
            add({"kind": "equip", "filter": f, "zones": zz, "owner": owner,
                 "count": 1, "alt": custom_alt})
        elif name in ("control_change", "control_swap"):
            add({"kind": "steal", "filter": f, "zones": zones or ["mzone"],
                 "owner": "opp", "count": 1, "alt": custom_alt})
        elif name == "discard":
            add({"kind": "discard_effect", "filter": f,
                 "zones": zones or ["hand"], "owner": owner, "count": 1,
                 "alt": custom_alt})
        elif name == "normal_summon":
            add({"kind": "extra_normal_summon", "filter": f,
                 "zones": ["hand"], "owner": "self", "count": 1,
                 "alt": custom_alt})
        elif name == "change_position":
            add({"kind": "position", "filter": f, "zones": zones or ["mzone"],
                 "owner": owner, "count": 1, "alt": custom_alt})
        elif name == "overlay":
            add({"kind": "overlay", "filter": f, "zones": [], "owner": "self",
                 "count": 1, "alt": custom_alt})
        else:
            if name:
                unmodeled.append({"kind": "op:" + str(name),
                                  "span": o.get("span")})
    # "treated as equip spell" from field/grave must not look like a GY send
    if "当作装备魔法卡" in desc and any(s.get("kind") == "equip"
                                       for s in supplies):
        supplies = [s for s in supplies if s.get("kind") != "send_to_grave"]
    # additional normal summon text fallback
    if any(w in desc for w in ("通常召唤最多", "追加通常召唤",
                               "可以进行通常召唤", "通常召唤的次数")):
        if not any(s.get("kind") == "extra_normal_summon" for s in supplies):
            m = re.search(r"通常召唤最多\s*(\d+)\s*次", desc)
            supplies.append({"kind": "extra_normal_summon", "owner": "self",
                             "count": int(m.group(1)) if m else 1,
                             "alt": None, "text_fallback": True,
                             "filter": {}, "zones": []})
    # self-return trigger: the card returns itself to hand
    for s in supplies:
        if s.get("kind") == "to_hand" and eff.get("trigger_subject_self") and ("这张卡加入手卡" in desc or "那张卡加入手卡" in desc or "此卡加入手卡" in desc):
            f = dict(s.get("filter") or {})
            f.update({"codes": [cid], "setcards": [], "type_groups": [], "race_groups": [], "attr_groups": [], "level_min": None, "level_max": None, "level_eq": None, "tuner": None})
            s["filter"] = f
            zs = eff.get("zones") or []
            if any(z in ("grave", "removed") for z in zs):
                s["zones"] = [z for z in ("grave", "removed") if z in zs]
            s["self_return"] = True
    # text fallbacks for missing R12 filter/zone details
    for s in supplies:
        k = s.get("kind")
        if k in ("search", "to_hand", "send_to_grave", "summon", "set",
                 "place_field"):
            zs = set(s.get("zones") or [])
            if s.get("self_return"):
                continue
            if k == "to_hand" and zs & {"removed", "mzone", "szone"}:
                continue
            if k == "search" and zs and "deck" not in zs:
                continue
            fb = _text_fallback(desc, k, cid)
            if fb:
                if U.filter_empty(s.get("filter") or {}):
                    if fb.get("filter"):
                        s["filter"] = fb["filter"]
                elif fb.get("filter"):
                    _merge_missing(s["filter"], fb["filter"])
                if fb.get("zones") and k in ("search", "to_hand",
                                             "send_to_grave", "summon"):
                    tz = fb["zones"]
                    if k == "to_hand" and ("墓地" in tz or "deck" in tz) and \
                            "deck" in tz:
                        s["zones"] = [z for z in ("deck", "grave", "hand")
                                      if z in tz] or s["zones"]
                    elif k in ("search", "send_to_grave") and "deck" in tz:
                        if "deck" not in (s.get("zones") or []):
                            s["zones"] = list(s.get("zones") or []) + ["deck"]
                    elif k == "summon" and tz:
                        s["zones"] = list(tz)
                s["text_fallback"] = True
    if any(w in desc for w in ("通常陷阱卡在盖放的回合发动",
                               "盖放的回合也能发动",
                               "盖放的回合直接发动",
                               "在盖放的回合发动")) and not any(
            s.get("kind") == "trap_same_turn" for s in supplies):
        supplies.append({"kind": "trap_same_turn", "owner": "self",
                         "count": 1, "alt": None, "text_fallback": True,
                         "filter": {}, "zones": []})
    # interaction / suppression text fallback
    if not any(s.get("kind") == "interaction" for s in supplies):
        inter = any(w in desc for w in (
            "那个效果无效", "那个发动无效", "效果无效", "发动无效",
            "效果直到回合结束时无效", "效果直到回合结束无效",
            "双方不能从卡组", "对方不能从卡组", "不能把卡加入手卡",
            "不能攻击宣言", "效果无效化"))
        if ("对方把怪兽特殊召唤" in desc and "抽" in desc):
            inter = True
        if inter and kind in ("quick", "trigger_optional", "trigger_forced",
                              "activate", "field", "continuous",
                              "single", "ignition"):
            add({"kind": "interaction", "type": "disable_effect",
                 "owner": "self", "filter": {}, "count": 1, "alt": None,
                 "text_fallback": True,
                 "needs_window": kind in ("quick", "trigger_optional",
                                          "trigger_forced")})
    # capabilities
    passive = kind in ("field", "continuous", "single")
    cap_names = []
    for p in caps:
        nm = p.get("name")
        if not nm:
            continue
        cap_names.append(nm)
        if nm == "self_special_summon":
            if not any(s["kind"] == "self_summon" for s in supplies):
                add({"kind": "self_summon", "filter": {}, "owner": "self",
                     "count": 1, "alt": None, "from_self": True,
                     "activation_zones": U.zones_from(
                         meta.get("self_locs") or []) or
                     [z for z in (eff.get("ranges") or [])]})
        elif nm == "extra_normal_summon":
            add({"kind": "extra_normal_summon", "filter": {}, "owner": "self",
                 "count": 1, "alt": None, "passive": passive})
        elif nm == "trap_same_turn":
            add({"kind": "trap_same_turn", "filter": {}, "owner": "self",
                 "count": 1, "alt": None, "passive": passive})
        elif nm in _INTERACTION_CAPS:
            add({"kind": "interaction", "type": nm, "owner": "self",
                 "filter": {}, "count": 1, "alt": None, "passive": passive})
        elif nm in _UTILITY_CAPS:
            add({"kind": "utility", "type": nm, "owner": "self",
                 "filter": {}, "count": 1, "alt": None, "passive": passive})
        elif nm in _LOCK_CAPS:
            continue  # locks handled from raw V2 extraction
        elif nm in ("restrict_attack", "grant_effect"):
            add({"kind": "utility", "type": nm, "owner": "self",
                 "filter": {}, "count": 1, "alt": None, "passive": passive})
        else:
            unmodeled.append({"kind": "cap:" + str(nm),
                              "span": p.get("span")})
    # passive flags for static ops
    for s in supplies:
        if s["kind"] not in ("self_summon", "draw", "damage", "interaction",
                             "utility", "tokens", "recover"):
            if passive and kind in ("field", "continuous"):
                s.setdefault("passive", True)
    return {"supplies": supplies, "used_exists": used,
            "unmodeled": unmodeled, "caps": cap_names, "alt": alt}
