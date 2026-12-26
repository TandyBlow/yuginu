"""Link description parsing and material filter rules (split from extra)."""
import itertools
import re
import sqlite3
from functools import lru_cache

from experiments.circular_v2.r251 import cards as C

from . import paths as P, semantics as SM, state as ST


DESC_RACE = {"恶魔族": 8, "战士族": 1, "魔法师族": 2, "天使族": 4, "不死族": 16,
             "机械族": 32, "龙族": 8192, "电子界族": 16777216, "幻神兽族": 33554432}


DESC_ATTR = {"光": 16, "暗": 32, "炎": 4, "水": 2, "风": 8, "地": 1, "神": 64}


PROC_KINDS = ("xyz", "link", "synchro", "fusion", "contact_fusion")


from .extra_link import (_desc_req_ok, material_ok_raw)


@lru_cache(maxsize=None)
def _desc_link_req(cid):
    desc = C.meta(int(cid)).get("desc") or ""
    m = re.search(r"包含([^。]+?)的怪兽", desc)
    if not m:
        return {}
    txt = m.group(1)
    flt = {}
    for name, race in DESC_RACE.items():
        if name in txt:
            flt["race_groups"] = [{"names": [], "bits": race}]
    attrs = [bits for name, bits in DESC_ATTR.items() if name + "属性" in txt]
    if attrs:
        flt["attr_groups"] = [{"names": [], "bits": sum(attrs)}]
    return flt


def _link_rating_combos(pool, cands, rating, mn, mx, req_flt, desc_req=None,
                        cap=24):
    out = []
    for k in range(int(mn or 1), int(mx or rating or 1) + 1):
        if k > len(cands):
            break
        if desc_req:
            cmin = desc_req.get("count_min")
            cmax = desc_req.get("count_max")
            if cmin is not None and k < cmin:
                continue
            if cmax is not None and k > cmax:
                continue
        for combo in itertools.combinations(range(len(cands)), k):
            ents = [cands[i] for i in combo]
            if req_flt and not any(
                    material_ok_raw(e, req_flt) for e in ents):
                continue
            if desc_req and not _desc_req_ok(pool, ents, desc_req):
                continue
            sums = {0}
            for e in ents:
                lvl = int(e.get("level") or 0)
                opts = {1, lvl} if e.get("is_link") and lvl > 0 else {1}
                sums = {s + o for s in sums for o in opts}
            if int(rating) in sums:
                out.append([e["ref"] for e in ents])
                if len(out) >= cap:
                    return out
    return out















