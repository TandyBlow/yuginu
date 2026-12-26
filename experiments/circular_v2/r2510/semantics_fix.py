"""Semantic post-processing helpers for parsed actions."""
import re
from functools import lru_cache

from experiments.circular_v2.r251 import cards as C

from .semantics_filter import compact_filter


def _merge_filters(filters):
    out = {}
    for f in filters:
        for k, v in compact_filter(f).items():
            if k in ("type_groups", "race_groups", "attr_groups"):
                if not out.get(k):
                    out[k] = list(v)
                else:
                    out[k] = list(out[k]) + [x for x in v if x not in out[k]]
            elif k == "setcards":
                out[k] = sorted(set(out.get(k) or []) | set(v))
            elif k == "codes":
                out[k] = sorted(set(out.get(k) or []) | set(v))
            elif k == "not_codes":
                out[k] = sorted(set(out.get(k) or []) | set(v))
            elif k == "abilities":
                out[k] = sorted(set(out.get(k) or []) | set(v))
            elif k == "unmodeled":
                out[k] = sorted(set(out.get(k) or []) | set(v))
            elif k not in out:
                out[k] = v
    return out


def _v2_effect(cid, eid):
    c = C.index_card(cid) or {}
    for e in c.get("effects") or ():
        if e.get("effect_id") == eid:
            return e
    return None


def _fusion_effect_info(cid, a):
    """Generic fusion-effect detection from parsed moves + V2 categories."""
    moves = a.get("moves") or []
    mvs = [m for m in moves if m["op"] == "special_summon_other" and
           "EXTRA" in m["from"]]
    e = _v2_effect(cid, a.get("eid")) or {}
    cats = [str(x) for x in (e.get("categories") or ())]
    is_fusion_cat = any("FUSION_SUMMON" in x for x in cats)
    if not mvs and not is_fusion_cat:
        return None
    flt = {}
    for m in mvs:
        flt = _merge_filters([flt, m.get("filter") or {}])
    if not flt:
        ex = []
        for r in e.get("requirements") or ():
            if r.get("kind") == "exists_card" and any(
                    "EXTRA" in str(z) for z in r.get("locations") or ()):
                ex.append(r.get("filter") or {})
        flt = _merge_filters(ex)
    if not flt:
        return None
    if not (flt.get("setcards") or any(
            g.get("mask") & 0x40 for g in flt.get("type_groups") or ())):
        return None
    desc = C.meta(cid).get("desc") or ""
    clauses = [c for c in re.split(r"[。\n；;]", desc) if c.strip()]
    if any("墓地的" in c and ("作为融合素材" in c or "作为融合材料" in c)
           for c in clauses):
        zones = ["GRAVE"]
    elif any("手卡·场上" in c and "融合素材" in c for c in clauses):
        zones = ["HAND", "FIELD"]
    elif any("场上的怪兽作为融合素材" in c for c in clauses):
        zones = ["FIELD"]
    else:
        zones = ["HAND", "FIELD"]
    to = "DECK" if ("回到卡组" in desc or "回到卡组·额外卡组" in desc) else "GRAVE"
    return {"target_filter": flt, "material_zones": zones,
            "material_to": to, "op": "fusion_summon"}


def _fix_locks(desc):
    out = []
    if re.search(r"不是[「『][^」』]+[」』]怪兽不能从额外卡组特殊召唤", desc):
        out.append({"kind": "extra_only",
                    "text": re.search(
                        r"不是[「『][^」』]+[」』]怪兽不能从额外卡组特殊召唤",
                        desc).group(0)})
    if "不能特殊召唤" in desc and "这个回合" in desc:
        out.append({"kind": "turn_no_ss", "text": "这个回合不能特殊召唤"})
    m = re.search(r"不用[^，。]+不能攻击宣言", desc)
    if m:
        out.append({"kind": "attack_lock", "text": m.group(0)})
    return out


_CIRC = "①②③④⑤⑥⑦⑧⑨⑩"


def _effect_text(cid, eid):
    e = _v2_effect(cid, eid) or {}
    idx = e.get("desc_idx")
    if idx is None:
        return None
    desc = C.meta(int(cid)).get("desc") or ""
    lines = [s.strip() for s in desc.replace("\r", "").split("\n") if s.strip()]
    eff = [s for s in lines if s and s[0] in _CIRC]

    def _passive(s):
        if "发动" in s:
            return False
        return any(k in s for k in ("只要", "不受", "不会被", "下降", "上升",
                                    "不会成为", "不受影响"))

    act = [s for s in eff if not _passive(s)]
    if 0 <= int(idx) < len(act):
        return act[int(idx)]
    return None


def _fix_field_only(a):
    desc = a.get("text") or ""
    if "不存在的场合或者只有" not in desc and \
            "没有怪兽或者只有" not in desc:
        return
    flt = None
    keep = []
    for grp in a.get("reqs") or ():
        only_self_field = all(
            (cl.get("owner") or "self") == "self" and
            set(cl.get("zones") or ()) <= {"MZONE", "ONFIELD"} for cl in grp)
        if only_self_field and grp:
            flt = grp[0].get("filter") or {}
        else:
            keep.append(grp)
    if flt is not None:
        a["reqs"] = keep
        a["field_only"] = flt


def _add_not_code(flt, cid):
    if not flt:
        return flt
    out = dict(flt)
    nc = list(out.get("not_codes") or [])
    if cid not in nc:
        nc.append(cid)
    out["not_codes"] = nc
    return out


def _fix_other(a, cid):
    txt = a.get("text") or ""
    if "其他" not in txt and "这张卡以外" not in txt and "自身以外" not in txt:
        return
    a["moves"] = [dict(m, filter=_add_not_code(m.get("filter") or {}, cid))
                  if m.get("filter") else m for m in a.get("moves") or ()]
    a["costs"] = [dict(c, filter=_add_not_code(c.get("filter") or {}, cid))
                  if c.get("filter") else c for c in a.get("costs") or ()]


from .semantics_costfix import _fix_costs


def _fix_self_from(a):
    # summon_self from MZONE while activated from hand is a no-op move
    for m in a.get("moves") or ():
        if m.get("op") == "summon_self" and "MZONE" in (m.get("from") or ()):
            if "HAND" in (a.get("zones") or ()) and \
                    "MZONE" not in (a.get("zones") or ()):
                m["from"] = ["HAND"]
    if "HAND" in (a.get("zones") or ()) and \
            "那个效果无效" in (a.get("text") or "") and \
            not any(m.get("op") in ("negate", "negate_target")
                    for m in a.get("moves") or ()):
        uns = list(a.get("unmodeled") or ())
        if "negate_target" not in uns:
            uns.append("negate_target")
        a["unmodeled"] = uns


@lru_cache(maxsize=20000)
def _extra_locks(cid):
    return _fix_locks(C.meta(int(cid)).get("desc") or "")


