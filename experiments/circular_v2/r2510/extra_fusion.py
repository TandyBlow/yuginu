"""Fusion material description enrichment and constraints."""
import re

from experiments.circular_v2.r251 import cards as C

from .extra_rules import DESC_ATTR, DESC_RACE
from . import state as ST


def _fusion_desc_constraints(target):
    desc = C.meta(int(target)).get("desc") or ""
    first = re.split(r"[。\r\n]", desc)[0] if desc else ""
    cons = set()
    for kw, name in (("种族不同", "diff_race"), ("不同种族", "diff_race"),
                     ("属性不同", "diff_attr"), ("不同属性", "diff_attr"),
                     ("相同属性", "same_attr"), ("属性相同", "same_attr"),
                     ("相同种族", "same_race"), ("种族相同", "same_race"),
                     ("卡名不同", "diff_name"), ("等级不同", "diff_level"),
                     ("等级相同", "same_level"), ("相同等级", "same_level")):
        if kw in first:
            cons.add(name)
    return cons


def _constraint_ok(pool, refs, cons):
    cids = [r.get("cid") for r in refs]
    if any(c is None for c in cids):
        return False
    cids = [int(c) for c in cids]
    metas = [C.meta(c) for c in cids]
    if "diff_race" in cons and len({m.get("race") for m in metas}) != len(cids):
        return False
    if "diff_attr" in cons and len({m.get("attribute") for m in metas}) != len(cids):
        return False
    if "same_attr" in cons and len({m.get("attribute") for m in metas}) != 1:
        return False
    if "same_race" in cons and len({m.get("race") for m in metas}) != 1:
        return False
    if "diff_name" in cons and len({C.name(c) for c in cids}) != len(cids):
        return False
    if "diff_level" in cons and len({C.level(c) for c in cids}) != len(cids):
        return False
    if "same_level" in cons and len({C.level(c) for c in cids}) != 1:
        return False
    return True


def _enrich_fusion_parts(target, parts):
    desc = C.meta(int(target)).get("desc") or ""
    first = re.split(r"[。\r\n]", desc)[0] if desc else ""
    attrs = [bits for name, bits in DESC_ATTR.items() if name + "属性" in first]
    races = [bits for name, bits in DESC_RACE.items() if name in first]
    if len(attrs) > 1 or len(races) > 1:
        return parts
    out = []
    for p in parts:
        f = dict(p.get("filter") or {})
        if attrs and not f.get("attr_groups"):
            f["attr_groups"] = [{"names": [], "bits": sum(attrs)}]
        if races and not f.get("race_groups"):
            f["race_groups"] = [{"names": [], "bits": sum(races)}]
        out.append(dict(p, filter=f))
    return out



def material_ok(pool, ent, part):
    codes = [int(c) for c in (part.get("codes") or ()) if c is not None]
    flt = part.get("filter")
    if part.get("requires_equipped_monster") and not \
            ent.get("equipped_with_monster"):
        return False
    if ent.get("cid") is not None:
        cid = int(ent["cid"])
        if not C.is_monster(cid):
            return False
        if part.get("requires_original_monster_fiend"):
            if not (C.type_bits(cid) & C.TYPE_MONSTER):
                return False
            if int(C.meta(cid).get("race") or 0) != 8:
                return False
        if codes and cid not in codes:
            return False
        if flt and not pool.matches(cid, flt):
            return False
        return True
    ef = ent.get("filter") or {}
    if not ef:
        return False
    has_monster = bool(ef.get("race_groups") or ef.get("attr_groups") or any(
        (g.get("mask") or 0) & 1 for g in ef.get("type_groups") or ()))
    if not has_monster:
        return False
    if codes:
        return False
    if flt:
        return ST.match_entity({"filter": ef}, flt)
    return True


def _part_combos(pool, cands, parts, allow_same=True, cap=24):
    """Assign distinct entity instances to fusion parts; return ref lists."""
    parts = [p for p in parts if p]
    if not parts:
        return []
    flat = []
    for p in parts:
        for _ in range(int(p.get("count") or 1)):
            flat.append(p)
    out = []

    def rec(i, chosen, used):
        if len(out) >= cap:
            return
        if i == len(flat):
            out.append([cands[j]["ref"] for j in chosen])
            return
        part = flat[i]
        seen_sig = set()
        for j, e in enumerate(cands):
            if j in used:
                continue
            if not material_ok(pool, e, part):
                continue
            sig = (e.get("cid"), str(e.get("filter")))
            if sig in seen_sig and not allow_same:
                continue
            seen_sig.add(sig)
            used.add(j)
            chosen.append(j)
            rec(i + 1, chosen, used)
            chosen.pop()
            used.remove(j)
            if len(out) >= cap:
                return

    rec(0, [], set())
    return out

