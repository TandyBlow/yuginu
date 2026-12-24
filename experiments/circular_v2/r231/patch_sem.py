"""Semantic normalization overlay for R23.1."""
from experiments.circular_v2.r23 import identity as ID

from .patch_state import _NORM_CACHE, _VIRTUAL_SEMANTICS, _ORIG


def _normalize_semantics(cid, sem):
    if cid in _NORM_CACHE:
        return _NORM_CACHE[cid]
    ident = sem.get("identity") or {}
    desc = ident.get("desc") or ""
    flags = ident.get("flags") or {}
    need_hand = "加入手卡" in desc
    ritual = bool(flags.get("ritual")) and "仪式魔法" in desc or \
        ("仪式召唤" in desc and bool(flags.get("spell") or
                                     flags.get("trap")))
    sem2 = dict(sem)
    changed = False
    effs = []
    for e in sem.get("effects") or ():
        e2 = dict(e)
        if need_hand:
            evs = set(e2.get("trigger_events") or ())
            zones = list(e2.get("zones") or ())
            if e2.get("trigger_like") and "TO_HAND" in evs and \
                    "hand" not in zones:
                e2["zones"] = zones + ["hand"]
                changed = True
        if ritual:
            sups = []
            for s in e2.get("supplies") or ():
                s2 = dict(s)
                if s2.get("kind") == "summon" and \
                        "extra" in (s2.get("zones") or []):
                    s2["zones"] = ["hand"]
                    f = dict(s2.get("filter") or {})
                    f["type_groups"] = [{"mask": 64, "names": ["TYPE_RITUAL"],
                                         "all": False}]
                    s2["filter"] = f
                    changed = True
                sups.append(s2)
            e2["supplies"] = sups
        sups = []
        for s in e2.get("supplies") or ():
            s2 = dict(s)
            if s2.get("kind") == "send_to_grave" and \
                    "hand" in (s2.get("zones") or []) and "丢弃" in desc:
                s2["discard"] = True
                if len(s2.get("zones") or []) > 1:
                    s2["zones"] = ["hand"]
                changed = True
            if s2.get("kind") == "discard_effect":
                s2["discard"] = True
                changed = True
            sups.append(s2)
        if sups:
            e2["supplies"] = sups
        evs2 = set(e2.get("trigger_events") or ())
        if e2.get("trigger_like") and "TO_GRAVE" in evs2 and any(
                w in desc for w in ("被效果从手卡丢弃", "被效果丢弃",
                                    "从手卡丢弃去墓地", "被丢弃去墓地")):
            e2["trigger_subject_self"] = True
            e2["discard_trigger"] = True
            zs0 = list(e2.get("zones") or ())
            for zz in ("hand", "grave"):
                if zz not in zs0:
                    zs0.append(zz)
            e2["zones"] = zs0
            changed = True
        if e2.get("trigger_like") and not e2.get("trigger_subject_self") \
                and not e2.get("trigger_filter") and \
                ("这张卡" in desc or "此卡" in desc):
            summon_ev = evs2 & {"SUMMON_SUCCESS", "SPSUMMON_SUCCESS",
                                "FLIP_SUMMON_SUCCESS"}
            if summon_ev and any(w in desc for w in (
                    "这张卡召唤", "这张卡特殊召唤", "这张卡反转召唤",
                    "此卡召唤", "此卡特殊召唤")):
                e2["trigger_subject_self"] = True
                changed = True
            elif "TO_GRAVE" in evs2 and any(w in desc for w in (
                    "这张卡被送去墓地", "此卡被送去墓地",
                    "这张卡送入墓地")):
                e2["trigger_subject_self"] = True
                changed = True
            elif "REMOVE" in evs2 and any(w in desc for w in (
                    "这张卡被除外", "此卡被除外")):
                e2["trigger_subject_self"] = True
                changed = True
        if "手卡1张仪式魔法卡" in desc:
            for d in e2.get("demands") or ():
                if d.get("kind") in ("have_zone", "target_zone") and \
                        "hand" in (d.get("zones") or []):
                    f = d.get("filter")
                    if isinstance(f, dict) and not any(
                            f.get(k) for k in ("type_groups", "setcards",
                                               "codes")):
                        f["type_groups"] = [{
                            "mask": ID.TYPE_SPELL | ID.TYPE_RITUAL,
                            "names": ["TYPE_SPELL", "TYPE_RITUAL"],
                            "all": True}]
                        changed = True
        zs = set(e2.get("zones") or ())
        sups_k = {s.get("kind") for s in e2.get("supplies") or ()}
        if e2.get("kind") in ("field", "single", "passive") and \
                "self_summon" in sups_k and \
                zs & {"hand", "grave", "removed"} and not e2.get("locks"):
            e2["kind"] = "ignition"
            e2["active"] = True
            changed = True
        effs.append(e2)
    import re
    attr_bits = {"地": 1, "水": 2, "炎": 4, "风": 8, "光": 16, "暗": 32}
    for seg in re.split(r"[。\n]", desc):
        if "丢弃" not in seg or "特殊召唤" not in seg:
            continue
        m = re.search(r"(\d+)星以上的?([地水炎风光明暗])?属性", seg)
        if not m:
            continue
        n = int(m.group(1))
        bit = attr_bits.get(m.group(2) or "")
        for e2 in effs:
            sups_k2 = {s.get("kind") for s in e2.get("supplies") or ()}
            if "self_summon" not in sups_k2:
                continue
            for d in e2.get("demands") or ():
                if d.get("kind") not in ("have_zone", "consume_zone"):
                    continue
                f = d.get("filter")
                if not isinstance(f, dict):
                    continue
                ag = f.get("attr_groups") or []
                if bit and ag and not any(int(g.get("bits") or 0) & bit
                                          for g in ag):
                    continue
                if f.get("level_min") is None:
                    f["level_min"] = n
                    changed = True
            for s in e2.get("supplies") or ():
                if s.get("kind") != "send_to_grave":
                    continue
                f = s.get("filter")
                if not isinstance(f, dict):
                    continue
                ag = f.get("attr_groups") or []
                if bit and ag and not any(int(g.get("bits") or 0) & bit
                                          for g in ag):
                    continue
                if f.get("level_min") is None:
                    f["level_min"] = n
                    changed = True
    if not changed:
        _NORM_CACHE[cid] = sem
        return sem
    sem2["effects"] = effs
    _NORM_CACHE[cid] = sem2
    return sem2


def _semantics(cid):
    cid = int(cid)
    if cid in _VIRTUAL_SEMANTICS:
        return _VIRTUAL_SEMANTICS[cid]
    return _normalize_semantics(cid, _ORIG["semantics"](cid))
