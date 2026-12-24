"""Virtual identity-overlay counterfactuals and boundary cases (F-L)."""
from contextlib import contextmanager

from . import effect_parse as EP
from . import identity as ID
from . import roles as RL

_VID_BASE = 990000000
_VID = [_VID_BASE]


def _next_vid():
    _VID[0] += 1
    return _VID[0]


@contextmanager
def virtual_overlays(specs):
    """Register in-memory virtual cards; never edits cards.cdb."""
    created = []
    for s in specs:
        vid = s.get("id") or _next_vid()
        ID.register_virtual(vid, s["base"], s.get("overlay"),
                            desc=s.get("desc"), name=s.get("name"))
        created.append(vid)
    EP._card_semantics_cached.cache_clear()
    try:
        yield created
    finally:
        for vid in created:
            ID._VIRTUAL.pop(vid, None)
        EP._card_semantics_cached.cache_clear()


def _deck_with(deck, base, vid):
    return {"main": [vid if int(c) == int(base) else c
                     for c in deck.get("main") or []],
            "extra": [vid if int(c) == int(base) else c
                      for c in deck.get("extra") or []]}


def run_change(base, deck_name, overlay, deck=None, depth=4, budget=260,
               choice_cap=4):
    from . import decks as DK
    deck = deck or DK.load_deck(deck_name)
    base_r = RL.analyze_card(base, deck=deck, depth=depth, budget=budget,
                             choice_cap=choice_cap)
    ed_base = _cs_digest(base)
    with virtual_overlays([{"base": base, "overlay": overlay}]) as vids:
        vid = vids[0]
        vdeck = _deck_with(deck, base, vid)
        ed_v = _cs_digest(vid)
        ch_r = RL.analyze_card(vid, deck=vdeck, depth=depth, budget=budget,
                               choice_cap=choice_cap)
    rb = {k: v.get("status") for k, v in base_r["roles"].items()}
    rc = {k: v.get("status") for k, v in ch_r["roles"].items()}
    added = sorted(set(rc) - set(rb))
    removed = sorted(set(rb) - set(rc))
    changed = {k: [rb[k], rc[k]] for k in rb if k in rc and rb[k] != rc[k]}
    return {
        "base": base, "base_name": ID.identity(base)["name"],
        "overlay": overlay, "virtual_id": vid,
        "base_roles": rb, "virtual_roles": rc,
        "added_roles": added, "removed_roles": removed,
        "changed_status": changed,
        "effects_semantics_equal": ed_base == ed_v,
        "base_materials": [m.get("extra_name") for m in
                           (base_r.get("roles", {}).get("material_for_extra", {})
                            .get("evidence") or [])][:6],
        "virtual_materials": [m.get("extra_name") for m in
                              (ch_r.get("roles", {}).get("material_for_extra", {})
                               .get("evidence") or [])][:6],
    }


def _cs_digest(cid):
    cs = EP.card_semantics(cid)
    return [(e.get("eid"), e.get("kind"), e.get("trigger_like"),
             e.get("trigger_subject_self"), tuple(e.get("trigger_events") or ()),
             tuple((s.get("kind"), tuple(s.get("zones") or ()),
                    (s.get("filter") or {}).get("codes"))
                   for s in e.get("supplies") or ()),
             tuple((d.get("kind"), tuple(d.get("zones") or ()))
                   for d in e.get("demands") or ()))
            for e in (cs.get("effects") or ())]


BOUNDARY_CASES = [
    {"id": "F", "tag": "虚拟动点甲（陀螺模板）", "base": 81275020,
     "deck": "speedroid", "overlay": {"type": (0x1 | 0x20) | 0x1000,
                                      "level_raw": 3, "race_id": 8,
                                      "attr_id": 4, "setcode": 0},
     "expect": "核心动点语义保持；等级/种族/属性/字段变化影响素材与伙伴匹配"},
    {"id": "G", "tag": "虚拟伪动点乙（照魔师模板）", "base": 18319762,
     "deck": "icebarrier_built",
     "overlay": {"race_id": 8, "attr_id": 32, "level_raw": 4,
                 "setcode": 0},
     "expect": "仍为伪动点/条件型；属性·种族变化影响冰结界素材与搭档"},
    {"id": "H", "tag": "虚拟一卡动点丙（圆武模板）", "base": 36521307,
     "deck": "zhanji", "overlay": {"type": 0x1 | 0x20, "level_raw": 5,
                                   "race_id": 32, "attr_id": 1,
                                   "setcode": 0},
     "expect": "效果语义不变；等级/电子界身份变化影响额外素材与通召身板"},
    {"id": "I", "tag": "虚拟补点丁（镜魔师模板）", "base": 9396662,
     "deck": "icebarrier_built",
     "overlay": {"type": 0x1 | 0x20 | 0x1000, "level_raw": 3,
                 "race_id": 2, "attr_id": 16},
     "expect": "补点角色保持；调整标记开启同调素材可能性"},
    {"id": "J", "tag": "虚拟复合戊（镇魂棺模板）", "base": 2463794,
     "deck": "fiendsmith",
     "overlay": {"race_id": 1, "attr_id": 1, "setcode": 0},
     "expect": "恶魔·光素材身份丧失，改变连接/融合素材与自跳条件"},
    {"id": "K", "tag": "虚拟陷阱己（狂时钟模板）", "base": 2511,
     "deck": "labrynth",
     "overlay": {"level_raw": 1, "race_id": 1, "attr_id": 32,
                 "setcode": 0},
     "expect": "陷阱条件型角色不变；等级/种族改变素材与通召身板"},
    {"id": "L", "tag": "虚拟检索庚（知更鸟模板）", "base": 18940725,
     "deck": "floowandereeze_built",
     "overlay": {"level_raw": 4, "race_id": 512, "attr_id": 8,
                 "setcode": 0},
     "expect": "通召检索动点保持；等级/鸟兽身份变化影响素材与检索匹配"},
]


VIRTUAL_MATRIX = [
    {"key": "level_4_to_5", "base": 36521307, "deck": "zhanji",
     "overlay": {"level_raw": 5}, "desc": "等级4→5"},
    {"key": "light_to_dark", "base": 36521307, "deck": "zhanji",
     "overlay": {"attr_id": 32}, "desc": "光→暗"},
    {"key": "cyberse_to_fiend", "base": 36521307, "deck": "zhanji",
     "overlay": {"race_id": 8}, "desc": "电子界→恶魔"},
    {"key": "tuner_toggle_on", "base": 9396662, "deck": "icebarrier_built",
     "overlay": {"type": 0x1 | 0x20 | 0x1000}, "desc": "非调整→调整"},
    {"key": "tuner_toggle_off", "base": 81275020, "deck": "speedroid",
     "overlay": {"type": 0x1 | 0x20}, "desc": "调整→非调整"},
    {"key": "archetype_removed", "base": 35552985, "deck": "fiendsmith",
     "overlay": {"setcode": 0}, "desc": "字段→无字段"},
    {"key": "fiend_light_to_warrior_earth", "base": 2463794,
     "deck": "fiendsmith",
     "overlay": {"race_id": 1, "attr_id": 1, "setcode": 0},
     "desc": "恶魔·光→战士·地且去字段"},
]


def run_identity_matrix(depth=4, budget=260, choice_cap=4):
    out = []
    for item in VIRTUAL_MATRIX:
        res = run_change(item["base"], item["deck"], item["overlay"],
                         depth=depth, budget=budget, choice_cap=choice_cap)
        out.append({"key": item["key"], "desc": item["desc"],
                    "result": res})
    return out


def run_boundaries(depth=4, budget=260, choice_cap=4):
    out = []
    for case in BOUNDARY_CASES:
        spec = dict(case)
        res = run_change(case["base"], case["deck"], case["overlay"],
                         depth=depth, budget=budget, choice_cap=choice_cap)
        spec["result"] = res
        out.append(spec)
    return out
