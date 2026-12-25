"""Extract unified capabilities from V2 JSON (and raw fallback)."""
from experiments.circular_v2.r12 import v2_effects as VE

from . import model as M
from . import v2_astx as AX
from . import v2_misc as MI
from . import v2_negate as NG
from . import v2_raw as RW
from . import v2_removal as RM
from . import v2_support as S
from . import v2_win as WI


def _is_top(rec):
    eid = rec.get("effect_id") or ""
    return eid.startswith("e") and eid[1:].isdigit()


def _is_gen(rec):
    return "@" in (rec.get("effect_id") or "")


def _top_id(rec):
    return rec.get("effect_id") if _is_top(rec) else None


def _parent_map(records):
    tops = [r for r in records if _is_top(r)]
    out = {}
    for r in records:
        if not _is_gen(r):
            continue
        if r.get("clone_of"):
            out[r["effect_id"]] = r["clone_of"]
            continue
        suffix = r["effect_id"].rsplit("@", 1)[-1]
        hit = None
        for t in tops:
            for ref in (t.get("handlers") or {}).values():
                s = str(ref)
                if s.endswith("." + suffix) or s.endswith("/" + suffix):
                    hit = t["effect_id"]
                    break
            if hit:
                break
        out[r["effect_id"]] = hit or ""
    return out


def extract_doc(card_id, doc, meta):
    recs, _ = VE.flatten_effects(doc, card_id)
    parents = _parent_map(recs)
    direct = {}
    for r in recs:
        direct[r["effect_id"]] = AX.analyze_effect(doc, card_id, r,
                                                   follow_set=False)
    parent_erase = {}
    for r in recs:
        if not _is_top(r):
            continue
        parent_erase[r["effect_id"]] = NG.has_erase(direct[r["effect_id"]])
    caps = []
    for r in recs:
        eid = r["effect_id"]
        d = direct[eid]
        gen = _is_gen(r)
        if gen and r.get("clone_of"):
            continue
        pid = parents.get(eid, "")
        if not gen:
            caps += NG.classify_negate(card_id, meta, r, d, False)
            caps += NG.classify_erase(card_id, meta, r, d, False)
            caps += RM.classify_removal(card_id, meta, r, d)
            caps += MI.classify_protection(card_id, meta, r, d, False)
            caps += MI.classify_lock(card_id, meta, r, d, False)
            caps += WI.classify_recovery(card_id, meta, r, d)
            caps += WI.classify_win_burn(card_id, meta, r, d)
            caps += WI.classify_resource(card_id, meta, r, d)
        else:
            pe = bool(parent_erase.get(pid, False))
            caps += NG.classify_negate(card_id, meta, r, d, True, pid, pe)
            caps += NG.classify_erase(card_id, meta, r, d, pe, True, pid)
            caps += MI.classify_protection(card_id, meta, r, d, True)
            caps += MI.classify_lock(card_id, meta, r, d, True)
            # generated removal/win/recovery is left to the parent effect
            if S.has_call(d, "NegateActivation", "NegateEffect", "NegateSummon"):
                pass
    range_map = {r["effect_id"]: list(r.get("ranges") or ()) for r in recs}
    for c in caps:
        key = c.effect_id
        if key.startswith("granted:"):
            key = key.split(":", 1)[1]
        elif key.startswith("generated:"):
            key = key.split(":", 1)[1]
        if key in range_map:
            c.extra["ranges"] = range_map[key]
    # dedupe generated self-locks/protection duplicated by parent effects
    out, seen, seen_pl = [], set(), set()
    for c in caps:
        key = (c.kind, c.card_id, c.effect_id, c.activation_group,
               tuple(c.subtypes), c.negate_mode, c.hardness)
        if key in seen:
            continue
        if c.kind in ("protection", "lock"):
            pl = (c.kind, c.card_id, tuple(c.subtypes))
            if pl in seen_pl:
                continue
            seen_pl.add(pl)
        seen.add(key)
        out.append(c)
    return out


def extract_card(card_id, doc, meta, raw_lua=None, status="complete"):
    caps = []
    if doc is not None:
        caps = extract_doc(card_id, doc, meta)
    if raw_lua and (doc is None or not caps):
        caps = RW.extract_raw(card_id, meta, raw_lua)
    for c in caps:
        c.evidence = "V0_v2_ast" if c.source == "v2_ast" else "V0_raw_lua"
        if c.source == "raw_lua":
            c.unmodeled = list(c.unmodeled) + ["raw_regex_fallback"]
        if status == "partial" and c.source == "v2_ast":
            c.unmodeled = list(c.unmodeled) + ["v2_partial"]
    return caps


def summarize(caps):
    return M.cap_vector(caps)
