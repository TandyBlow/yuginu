"""Extra-deck material requirement parsing (database + text + V2 hints)."""
import re

from . import identity as ID

_ARCH_LOADED = {}


def _arch_maps():
    if _ARCH_LOADED:
        return _ARCH_LOADED
    name_to_sc, sc_to_name = {}, {}
    try:
        txt = ID.paths.STRINGS.read_text(encoding="utf-8", errors="replace")
    except OSError:
        txt = ""
    for raw in txt.splitlines():
        if not raw.startswith("!setname "):
            continue
        rest = raw[len("!setname "):]
        code_s, _, tail = rest.partition(" ")
        try:
            sc = int(code_s, 16)
        except ValueError:
            continue
        name = tail.split("\t")[0].strip()
        if name:
            name_to_sc.setdefault(name, sc & 0xFFFF)
            sc_to_name.setdefault(sc & 0xFFFF, name)
    _ARCH_LOADED.update({"name_to_sc": name_to_sc, "sc_to_name": sc_to_name})
    return _ARCH_LOADED


_RACE_WORDS = {
    "战士": "WARRIOR", "魔法师": "SPELLCASTER", "天使": "FAIRY",
    "恶魔": "FIEND", "不死": "ZOMBIE", "机械": "MACHINE", "水": "AQUA",
    "炎": "PYRO", "岩石": "ROCK", "鸟兽": "WINGED_BEAST", "植物": "PLANT",
    "昆虫": "INSECT", "雷": "THUNDER", "龙": "DRAGON", "兽战士": "BEAST_WARRIOR",
    "兽": "BEAST", "恐龙": "DINOSAUR", "鱼": "FISH", "海龙": "SEA_SERPENT",
    "爬虫类": "REPTILE", "念动力": "PSYCHIC", "幻龙": "WYRM",
    "电子界": "CYBERSE", "幻想魔": "ILLUSION", "幻神兽": "DIVINE_BEAST",
}
_ATTR_WORDS = {"地": "EARTH", "水": "WATER", "炎": "FIRE", "风": "WIND",
               "光": "LIGHT", "暗": "DARK", "神": "DIVINE"}
_RACE_NAME_TO_ID = {v: k for k, v in ID.RACES.items()}
_ATTR_NAME_TO_ID = {v: k for k, v in ID.ATTRS.items()}


def _first_line(desc):
    for line in (desc or "").replace("\r", "\n").split("\n"):
        s = line.strip()
        if s:
            return s
    return ""


def _is_card_name(token):
    try:
        return ID.raw(int(token)) is not None
    except Exception:
        return False


def _arch_to_sc(name):
    am = _arch_maps()["name_to_sc"]
    if name in am:
        return am[name]
    for k, v in am.items():
        if name and (name in k or k in name):
            return v
    return None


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
    for w, en in _RACE_WORDS.items():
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


def parse_materials(code, ident=None):
    ident = ident or ID.identity(code)
    if not ident["flags"].get("extra_deck"):
        return None
    desc = ident.get("desc") or ""
    line = _first_line(desc)
    f = ident["flags"]
    if not line:
        return {"kind": "unknown", "text": "", "status": "unmodeled",
                "parts": [], "source": code}
    if f["link"]:
        kind = "link"
    elif f["xyz"]:
        kind = "xyz"
    elif f["synchro"]:
        kind = "synchro"
    elif f["fusion"]:
        kind = "fusion"
    elif f["ritual"]:
        kind = "ritual"
    else:
        kind = "unknown"
    if kind == "fusion" and ("融合" not in line and "+" not in line and "＋" not in line):
        for ln in desc.splitlines():
            s = ln.strip()
            if not s or s[0] in "①②③④●":
                continue
            if ("融合" in s or "+" in s or "＋" in s or "×" in s) and "怪兽" in s:
                line = s
                break
    text = line
    if "或" in text and "或者" in text:
        return {"kind": kind, "text": text, "status": "unmodeled",
                "parts": [], "source": code,
                "note": "alternative material wording"}
    parts = []
    if kind in ("fusion", "synchro"):
        segs = re.split(r"[＋+]", text)
        if kind == "synchro" and len(segs) == 1:
            m = re.search(r"调整.*?([0-9]+只以上|怪兽[0-9]+只)", text)
            if m:
                segs = ["调整", "调整以外的怪兽1只以上"]
        for s in segs:
            if s.strip():
                parts.append(_parse_part(s, kind))
    elif kind == "xyz":
        parts.append(_parse_part(text, kind))
    elif kind == "link":
        p = _parse_part(text, kind)
        p["link_rating"] = ident["link"] or 0
        if "卡名不同" in text:
            p["distinct_codes"] = True
            p["patterns"].append("distinct_codes")
        if "衍生物以外" in text or "衍生物以外" in text:
            p["exclude_token"] = True
        # link summon needs exactly link rating materials unless text says
        p["count"] = max(p["count"], ident["link"] or p["count"])
        parts.append(p)
    else:
        return {"kind": kind, "text": text, "status": "unmodeled",
                "parts": [], "source": code}
    status = "ok"
    notes = []
    if any("unmodeled" in p["patterns"] for p in parts):
        status = "partial"
    if kind == "fusion" and "融合召唤" in desc and "融合怪兽" in text:
        pass
    if any(tok in text for tok in ("从额外卡组", "接触融合", "灵摆召唤")):
        # Extra-deck contact/pendulum wording needs stricter engine checks.
        if "接触融合" in text:
            status = "partial"
            notes.append("contact fusion not fully modeled")
    return {"kind": kind, "text": text, "status": status, "parts": parts,
            "source": code, "notes": notes, "link_rating": ident.get("link")}


def part_matches(ident, part):
    if not ident["flags"].get("monster"):
        return False
    if part.get("exclude_token") and ident.get("is_token"):
        return False
    return ID.match_filter(ident, part["filter"])


def match_field(field_codes, spec, identities=None, limit=12):
    """Return lists of field indices forming a legal material set."""
    identities = identities or {}
    parts = spec.get("parts") or []
    if not parts:
        return []
    idents = [identities.get(c) or ID.identity(c) for c in field_codes]
    out = []
    used = set()
    chosen = []

    def dfs(pi, consumed):
        if len(out) >= limit:
            return
        if pi == len(parts):
            out.append(tuple(sorted(consumed)))
            return
        part = parts[pi]
        need = part.get("count", 1)
        cand = [i for i, x in enumerate(idents)
                if i not in consumed and part_matches(x, part)]
        if len(cand) < need:
            return
        if part.get("distinct_codes"):
            # choose combos with distinct names
            combos = []
            def pick(start, acc, names):
                if len(acc) == need:
                    combos.append(tuple(acc)); return
                for j in range(start, len(cand)):
                    i = cand[j]
                    nm = idents[i]["name_key"]
                    if nm in names:
                        continue
                    pick(j + 1, acc + [i], names | {nm})
            pick(0, [], set())
        else:
            if need == 1:
                combos = [(i,) for i in cand]
            else:
                from itertools import combinations
                combos = list(combinations(cand, need))
        for comb in combos[:limit]:
            dfs(pi + 1, consumed | set(comb))

    dfs(0, set())
    return out


def describe_materials(spec):
    if not spec or not spec.get("parts"):
        return "未解析素材要求"
    kind = {"fusion": "融合", "synchro": "同调", "xyz": "超量",
            "link": "连接", "ritual": "仪式"}.get(spec.get("kind"), "额外")
    return "%s素材：%s（%s）" % (kind, spec.get("text", ""), spec["status"])
