"""Generic material-requirement parsing from card text (first line)."""
import re

from . import card_meta as CM
from .resources import CN_RACE as CM_CN_RACE


def _first_line(desc):
    for line in (desc or "").replace("\r", "\n").split("\n"):
        s = line.strip()
        if s:
            return s
    return ""


def parse_materials(code):
    m = CM.meta(code)
    f = CM.type_flags(code)
    line = _first_line(m.get("desc") or "")
    if not line:
        return None
    if f["xyz"]:
        mm = re.search(r"(\d+)星怪兽\s*[×xX]?\s*(\d+)只?(以上)?", line)
        if mm:
            lv, cnt = int(mm.group(1)), int(mm.group(2))
            return {"text": line, "source": code,
                    "parts": [{"patterns": ["monster", f"level:{lv}"],
                               "count": cnt,
                               "at_least": bool(mm.group(3))}],
                    "kind": "xyz"}
        if "相同等级" in line:
            mm2 = re.search(r"(\d+)只以上?", line)
            return {"text": line, "source": code, "kind": "xyz_generic",
                    "parts": [{"patterns": ["monster"],
                               "count": int(mm2.group(1)) if mm2 else 2,
                               "at_least": True, "same_level": True}]}
    if f["link"]:
        mm = re.search(r"(效果)?怪兽\s*(\d+)只?(以上)?", line)
        if mm:
            pats = ["monster"] + (["effect_monster"] if mm.group(1) else [])
            for cn, en in CM_CN_RACE.items():
                if cn + "族" in line:
                    pats.append("race:" + en)
                    break
            lm = re.search(r"(\d+)星以下", line)
            if lm:
                pats.append("level_le_4" if int(lm.group(1)) <= 4
                            else f"level:{int(lm.group(1))}")
            lr = int(m.get("level") or 0) & 0xff
            unmodeled = any(tok in line for tok in
                            ("通常召唤", "攻击力", "守备力", "等级", "属性",
                             "种族"))
            return {"text": line, "source": code, "kind": "link",
                    "link_rating": lr, "unmodeled": unmodeled,
                    "parts": [{"patterns": pats,
                               "count": int(mm.group(2)),
                               "at_least": bool(mm.group(3)),
                               "distinct_codes": "卡名不同" in line,
                               "link_rating": lr}]}
    if f["synchro"]:
        if "调整" in line:
            mm = re.search(r"调整以外的怪兽\s*(\d+)只?(以上)?", line)
            cnt = int(mm.group(1)) if mm else 1
            pats_t = ["monster", "tuner"]
            pats_n = ["monster", "non_tuner"]
            return {"text": line, "source": code, "kind": "synchro",
                    "parts": [
                        {"patterns": pats_t, "count": 1, "at_least": False},
                        {"patterns": pats_n, "count": cnt,
                         "at_least": bool(mm.group(2)) if mm
                         else True}]}
    if f["fusion"] and ("融合" in line or "＋" in line or "+" in line):
        return None
    return None


def generic_material_req(mat, used_count=None):
    """Convert parsed material parts to generic_card requirement dicts."""
    out = []
    for part in mat.get("parts") or []:
        cnt = part["count"]
        if used_count is not None and len(mat.get("parts") or []) == 1:
            cnt = used_count
        req = {
            "kind": "generic_card", "zone": "mzone",
            "consume": True, "count": cnt,
            "patterns": list(part.get("patterns") or ["monster"]),
            "at_least": bool(part.get("at_least")),
            "distinct_codes": bool(part.get("distinct_codes")),
            "same_level": bool(part.get("same_level")),
            "material_source": mat.get("source"),
            "material_kind": mat.get("kind"),
            "material_text": mat.get("text"),
        }
        lr = part.get("link_rating") or mat.get("link_rating")
        if lr:
            req["link_rating"] = int(lr)
        if mat.get("unmodeled"):
            req["unmodeled"] = True
        out.append(req)
    return out
