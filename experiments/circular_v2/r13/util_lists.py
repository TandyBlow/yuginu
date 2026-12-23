"""Cached helper card lists derived generically from the V2 relation index."""
from . import schema

_CACHE = {}


def _c(ctx):
    return _CACHE.setdefault(ctx.index_path, {})


def _profiles_for_event(ctx, event):
    key = "ev:" + event
    c = _c(ctx)
    if key in c:
        return c[key]
    keyed = {}
    for r in ctx.reqs("event", event):
        keyed.setdefault((r["card_id"], r["effect_id"]), r["atom"])
    out = []
    for (cid, eid), atom in keyed.items():
        prof = schema.profile(ctx, cid, eid)
        if prof:
            out.append((cid, eid, prof))
    c[key] = out
    return out


def summon_activators(ctx):
    """Main-deck lvl<=4 monsters with a simple on-summon monster effect."""
    if "activators" in _c(ctx):
        return _c(ctx)["activators"]
    out = []
    for cid, eid, prof in _profiles_for_event(ctx, "EVENT_SUMMON_SUCCESS"):
        meta = ctx.meta(cid)
        if schema.norm_type(meta) != "monster" or schema.is_extra(meta):
            continue
        if schema.level_of(meta) > 4:
            continue
        if prof["kind"] not in ("trigger_forced", "trigger_optional"):
            continue
        if prof["other_reqs"] or prof["exists"] or prof["costs"]:
            continue
        if prof["events_any"]:
            continue
        evs = [e for x in prof["events"] for e in x["events"]]
        if any(e not in ("EVENT_SUMMON_SUCCESS", "EVENT_NORMAL_SUMMON")
               for e in evs):
            continue
        prov = prof["provisions"]
        if not (prov["ops"] or prov["events"] or prov["caps"]
                or prov["passive"]):
            continue
        out.append((cid, eid, prof))
    out.sort(key=lambda x: (0 if x[2]["mandatory"] else 1, x[0], str(x[1])))
    _c(ctx)["activators"] = out
    return out


def simple_spells(ctx):
    """Spell cards activatable from hand with no extra requirements."""
    if "spells" in _c(ctx):
        return _c(ctx)["spells"]
    out = []
    for cid, eid, prof in _profiles_for_event(ctx, "EVENT_FREE_CHAIN"):
        if prof["card_type"] != "spell" or prof["kind"] != "activate":
            continue
        if prof["other_reqs"] or prof["targets"] or prof["exists"]:
            continue
        if prof["costs"] or prof["events_any"]:
            continue
        if [e for x in prof["events"] for e in x["events"]] not in (
                ["EVENT_FREE_CHAIN"], []):
            continue
        if not prof["provisions"]["ops"]:
            continue
        out.append((cid, eid, prof))
    out.sort(key=lambda x: (x[0], str(x[1])))
    _c(ctx)["spells"] = out
    return out


def targeting_index(ctx):
    """{(card, effect): [target_select atoms]} built from the index."""
    if "tgt_idx" in _c(ctx):
        return _c(ctx)["tgt_idx"]
    idx = {}
    rows = ctx.reqs("exists_card", "filtered") + ctx.reqs("exists_card", "*")
    for r in rows:
        a = r["atom"]
        if a.get("role") != "target_select":
            continue
        if a.get("call") not in schema.TARGET_CALLS:
            continue
        idx.setdefault((r["card_id"], r["effect_id"]), []).append(a)
    _c(ctx)["tgt_idx"] = idx
    return idx


def targeting_candidates(ctx, meta, allowed):
    key = ("tgt", meta.get("id"), tuple(sorted(allowed)))
    c = _c(ctx)
    if key in c:
        return c[key]
    out = []
    from ..r12 import v2_filters as F
    for (cid, eid), atoms in targeting_index(ctx).items():
        hit = False
        for a in atoms:
            if a.get("negated"):
                continue
            locs = set(a.get("locations") or ())
            if locs and not (locs & {"MZONE", "ONFIELD"}):
                continue
            if F.match_filter(meta, a.get("filter") or {}):
                hit = True
                break
        if not hit:
            continue
        prof = schema.profile(ctx, cid, eid)
        if prof is None:
            continue
        if prof["card_type"] not in allowed or prof["kind"] != "activate":
            continue
        out.append((cid, eid, prof))
    out.sort(key=lambda x: (0 if x[2]["card_type"] == "spell" else 1,
                            len(x[2]["other_reqs"]) + len(x[2]["costs"])
                            + len(x[2]["exists"]), x[0], str(x[1])))
    c[key] = out
    return out


def simple_monsters(ctx):
    """Normal main-deck monsters level<=4 usable as summon material / dummy."""
    if "monsters" in _c(ctx):
        return _c(ctx)["monsters"]
    out = []
    for cid in ctx.all_card_ids():
        meta = ctx.meta(cid)
        if not (int(meta.get("type", 0)) & 0x1):
            continue
        if int(meta.get("type", 0)) & schema.EXTRA_MASK:
            continue
        if not (int(meta.get("type", 0)) & 0x10):
            continue
        if schema.level_of(meta) > 4:
            continue
        out.append(cid)
        if len(out) >= 12:
            break
    _c(ctx)["monsters"] = out
    return out
