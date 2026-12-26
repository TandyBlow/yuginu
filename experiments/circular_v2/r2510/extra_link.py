"""Link/material description text parsing helpers."""
import re
import sqlite3
from functools import lru_cache

from experiments.circular_v2.r251 import cards as C

from . import paths as P, semantics as SM, state as ST


@lru_cache(maxsize=None)
def _setname_codes():
    path = P.ROOT / "strings.conf"
    out = {}
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        if not line.startswith("!setname"):
            continue
        parts = line.split()
        if len(parts) < 3:
            continue
        try:
            code = int(parts[1], 16)
        except ValueError:
            continue
        for nm in parts[2:]:
            out.setdefault(nm, set()).add(code)
    return out


@lru_cache(maxsize=None)
def _name_to_cids():
    con = sqlite3.connect(f"file:{P.CARD_DB}?mode=ro", uri=True)
    try:
        rows = con.execute("select id,name from texts").fetchall()
    finally:
        con.close()
    out = {}
    for cid, name in rows:
        out.setdefault(name, []).append(int(cid))
    return out


def _alt_filters(part):
    base = {}
    from .extra_rules import DESC_ATTR, DESC_RACE
    q = re.findall(r"「([^」]+)」", part)
    noq = re.sub(r"「[^」]+」", "", part)
    races = [bits for name, bits in DESC_RACE.items() if name in noq]
    if races:
        base["race_groups"] = [{"names": [], "bits": sum(races)}]
    attrs = [bits for name, bits in DESC_ATTR.items()
             if name + "属性" in noq]
    if attrs:
        base["attr_groups"] = [{"names": [], "bits": sum(attrs)}]
    tmask = 0
    for kw, bit in (("连接", 0x4000000), ("融合", 0x40), ("同调", 0x2000),
                    ("超量", 0x800000), ("效果", 0x20), ("通常", 0x10)):
        if kw + "怪兽" in noq:
            tmask |= bit
    if tmask:
        base["type_groups"] = [{"mask": tmask, "names": [], "all": False}]
    if "调整怪兽" in noq or "调整" in noq and "非调整" not in noq:
        base["tuner"] = True
    m = re.search(r"(\d+)星以下", noq)
    if m:
        base["level_max"] = int(m.group(1))
    m = re.search(r"(\d+)星以上", noq)
    if m:
        base["level_min"] = int(m.group(1))
    m = re.search(r"(\d+)星(?!以)", noq)
    if m:
        base["level_eq"] = int(m.group(1))
    if not base and not q:
        if noq.strip() not in ("怪兽", ""):
            return []
    if q:
        alts = []
        sn = _setname_codes()
        nc = _name_to_cids()
        for nm in q:
            if nm in sn:
                for code in sorted(sn[nm]):
                    alts.append(dict(base, setcards=[int(code)]))
            elif nm in nc:
                for cid in nc[nm]:
                    alts.append(dict(base, codes=[int(cid)]))
            else:
                alts.append(dict(base))
        return alts
    return [base]


@lru_cache(maxsize=None)
def parse_link_desc(target):
    desc = C.meta(int(target)).get("desc") or ""
    first = re.split(r"[\r\n]", desc)[0].strip() if desc else ""
    if not first:
        return None
    for kw in ("通常召唤的", "攻击力", "守备力", "额外怪兽区域",
               "以外的", "特殊召唤的", "等级"):
        if kw in first:
            return {"blocked": "unsupported_link_text:" + kw}
    m = re.search(r"(\d+)只以上", first)
    if m:
        cmin, cmax = int(m.group(1)), None
        cut = m.start()
    else:
        m = re.search(r"(\d+)只", first)
        if not m:
            return None
        cmin = cmax = int(m.group(1))
        cut = m.start()
    prefix = first[:cut]
    if "包含" in prefix:
        mode = "any"
        body = prefix.split("包含", 1)[1]
        if body.endswith("的怪兽"):
            body = body[:-3]
    else:
        mode = "each"
        body = prefix
    alts = []
    for part in re.split(r"或者|或", body):
        part = part.strip()
        if not part:
            continue
        if part.endswith("的怪兽"):
            part = part[:-3]
        alts.extend(_alt_filters(part))
    if not alts:
        return {"blocked": "unparsed_link_materials"}
    return {"mode": mode, "alts": alts, "count_min": cmin, "count_max": cmax}


def material_ok_desc(pool, ent, alts):
    if ent.get("cid") is not None:
        cid = int(ent["cid"])
        if not C.is_monster(cid):
            return False
        for alt in alts:
            if not alt or SM.filter_match(cid, alt):
                return True
        return False
    ef = ent.get("filter") or {}
    if not ef:
        return False
    for alt in alts:
        if not alt or ST.match_entity({"filter": ef}, alt):
            return True
    return False


def _desc_req_ok(pool, ents, desc_req):
    alts = desc_req.get("alts") or [{}]
    hits = [material_ok_desc(pool, e, alts) for e in ents]
    if desc_req.get("mode") == "each":
        return all(hits)
    return any(hits)


def material_ok_raw(e, flt):
    if e.get("cid") is not None:
        return SM.filter_match(e["cid"], flt or {})
    return ST._filter_subset(e.get("filter") or {}, flt or {})

