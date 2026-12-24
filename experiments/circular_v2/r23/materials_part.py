"""Material part parser and matcher."""
import re

from . import identity as ID
from .materials_base import (ID, _ATTR_NAME_TO_ID, _ATTR_WORDS,
                             _RACE_NAME_TO_ID, _RACE_WORDS, _arch_maps,
                             _arch_to_sc, _first_line, _is_card_name)


def _parse_part(text, kind):
    """Parse one material clause into {filter, patterns, count, at_least}."""
    raw = text.strip()
    f = {"type_groups": [{"mask": ID.TYPE_MONSTER, "names": ["TYPE_MONSTER"],
                          "all": False}], "race_groups": [], "attr_groups": [],
         "setcards": [], "codes": [], "not_codes": [], "negated": []}
    pats = ["monster"]
    at_least = "以上" in raw
    m_cnt = re.search(r"[×xX]\s*(\d+)", raw)
    cnt = int(m_cnt.group(1)) if m_cnt else 1
    if not m_cnt:
        m2 = re.search(r"(\d+)只", raw)
        if m2:
            cnt = int(m2.group(1))
    if "调整以外" in raw:
        pats.append("non_tuner")
        f["tuner"] = False
    elif "调整" in raw:
        pats.append("tuner")
        f["tuner"] = True
    if "效果怪兽" in raw:
        pats.append("effect_monster")
        f["type_groups"].append({"mask": ID.TYPE_EFFECT, "names": ["TYPE_EFFECT"],
                                 "all": False})
    if "通常召唤" in raw:
        pats.append("normal_summoned")
    m_atk = re.search(r"攻击力\s*(\d+)\s*(以下|以上)?", raw)
    if m_atk:
        v = int(m_atk.group(1))
        if m_atk.group(2) == "以下":
            f["attack_max"] = v
        elif m_atk.group(2) == "以上":
            f["attack_min"] = v
        else:
            f["attack_eq"] = v
        pats.append("atk:%s" % v)
    m_def = re.search(r"守备力\s*(\d+)\s*(以下|以上)?", raw)
    if m_def:
        v = int(m_def.group(1))
        if m_def.group(2) == "以下":
            f["defense_max"] = v
        elif m_def.group(2) == "以上":
            f["defense_min"] = v
        else:
            f["defense_eq"] = v
        pats.append("def:%s" % v)
    if "通常怪兽" in raw:
        pats.append("normal_monster")
        f["type_groups"].append({"mask": ID.TYPE_NORMAL, "names": ["TYPE_NORMAL"],
                                 "all": False})
    if "融合怪兽" in raw:
        f["type_groups"].append({"mask": ID.TYPE_FUSION, "names": ["TYPE_FUSION"],
                                 "all": False})
        pats.append("fusion")
    if "同调怪兽" in raw:
        f["type_groups"].append({"mask": ID.TYPE_SYNCHRO,
                                 "names": ["TYPE_SYNCHRO"], "all": False})
        pats.append("synchro")
    if "超量怪兽" in raw:
        f["type_groups"].append({"mask": ID.TYPE_XYZ, "names": ["TYPE_XYZ"],
                                 "all": False})
        pats.append("xyz")
    if "连接怪兽" in raw:
        f["type_groups"].append({"mask": ID.TYPE_LINK, "names": ["TYPE_LINK"],
                                 "all": False})
        pats.append("link")
    if "仪式怪兽" in raw:
        f["type_groups"].append({"mask": ID.TYPE_RITUAL, "names": ["TYPE_RITUAL"],
                                 "all": False})
    if "连接" in raw and "连接1" in raw:
        pass
    # level / rank
    m_lv = re.search(r"(\d+)星(以下|以上)?", raw)
    if m_lv:
        lv = int(m_lv.group(1))
        if m_lv.group(2) == "以下":
            f["level_max"] = lv
        elif m_lv.group(2) == "以上":
            f["level_min"] = lv
        else:
            f["level_eq"] = lv
        pats.append("level:%s" % lv)
    for w, en in _ATTR_WORDS.items():
        if (w + "属性") in raw:
            f["attr_groups"].append({"names": ["ATTRIBUTE_" + en],
                                     "bits": _ATTR_NAME_TO_ID[en]})
            pats.append("attr:" + en)
            break
    for w, en in sorted(_RACE_WORDS.items(), key=lambda kv: -len(kv[0])):
        if (w + "族") in raw:
            f["race_groups"].append({"names": ["RACE_" + en],
                                     "bits": _RACE_NAME_TO_ID[en]})
            pats.append("race:" + en)
            break
    # quoted names: archetype or exact card name
    for q in re.findall(r"「([^」]+)」", raw):
        sc = _arch_to_sc(q)
        if sc is not None:
            f["setcards"].append(sc)
            pats.append("set:%s" % q)
        else:
            try:
                cid = int(q)
                if ID.raw(cid):
                    f["codes"].append(cid)
                    pats.append("code:%s" % cid)
            except ValueError:
                pass
    # combine monster/extra type constraints with AND semantics
    masks = [int(g.get("mask") or 0) for g in f.get("type_groups") or ()]
    names = [n for g in f.get("type_groups") or ()
             for n in (g.get("names") or [])]
    if masks:
        mask = 0
        for m in masks:
            mask |= m
        f["type_groups"] = [{"mask": mask, "names": names, "all": True}]
    return {"raw": raw, "filter": f, "patterns": pats,
            "count": max(1, cnt), "at_least": at_least}


def part_matches(ident, part):
    if not ident["flags"].get("monster"):
        return False
    if part.get("exclude_token") and ident.get("is_token"):
        return False
    return ID.match_filter(ident, part["filter"])


def describe_materials(spec):
    if not spec or not spec.get("parts"):
        return "未解析素材要求"
    kind = {"fusion": "融合", "synchro": "同调", "xyz": "超量",
            "link": "连接", "ritual": "仪式"}.get(spec.get("kind"), "额外")
    return "%s素材：%s（%s）" % (kind, spec.get("text", ""), spec["status"])
