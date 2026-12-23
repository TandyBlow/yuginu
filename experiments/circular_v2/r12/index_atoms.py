"""Atom flattening and single-card extraction helpers for the index."""
from . import common


def _atom_name(kind, obj):
    if kind == "event":
        if obj.get("events"):
            return "|".join(obj["events"])
        return obj.get("event") or "?"
    if kind == "capability":
        return obj.get("name") or "?"
    if kind == "op":
        return obj.get("op") or "?"
    if kind == "exists_card":
        return "*" if not obj.get("filter") else "filtered"
    if kind == "self_location":
        return ",".join(obj.get("locations") or ())
    if kind == "trap_ready":
        return "prior_turn" if obj.get("needs_prior_turn") else "same_turn"
    return kind


def flatten_atoms(card):
    """Yield (direction, effect_id, kind, name, atom) rows."""
    for eff in card.get("effects") or ():
        eid = eff.get("effect_id") or "?"
        for r in eff.get("requirements") or ():
            k = r.get("kind", "?")
            yield ("requirement", eid, k, _atom_name(k, r), r)
        for p in eff.get("provisions") or ():
            k = p.get("kind", "?")
            name = _atom_name(k, p)
            if k == "event":
                name = p.get("event", "?")
            elif k in ("capability", "passive_effect", "restriction"):
                name = p.get("name") or p.get("code") or "?"
            elif k == "op":
                name = p.get("op", "?")
            elif k == "property":
                name = p.get("name", "?")
            yield ("provision", eid, k, name, p)


def _extract_with_doc(v2, cid, doc, libs, consts, status, sha):
    """Same as extract_card but reusing the already-loaded JSON blob."""
    from .extract_v2 import (_analyse_effect, _build_custom_map,
                             _effect_semantics, _inherit_parent_requirements)
    from . import v2_effects as VE
    from . import v2_handlers as H
    meta = common.card_meta(cid)
    flat, aliases = VE.flatten_effects(doc, cid)
    ctx = H.make_ctx(doc, libs, consts, cid)
    analyses = [_analyse_effect(e, ctx, meta) for e in flat]
    cmap = _build_custom_map(analyses, flat)
    effects = []
    for eff, an in zip(flat, analyses):
        sem = _effect_semantics(eff, an, meta, ctx, cmap)
        rec = {k: eff.get(k) for k in (
            "effect_id", "origin", "clone_of", "span", "types", "kind",
            "mandatory", "event_codes", "special_codes", "ranges",
            "properties", "categories", "count_limit", "count_limit_group",
            "label", "desc_idx", "handlers")}
        rec.update(sem)
        effects.append(rec)
    _inherit_parent_requirements(effects)
    return {"card_id": int(cid), "meta": meta, "path": f"script/c{cid}.lua",
            "v2_status": status, "unexplained": 0, "rt_det": 0,
            "v2_sha256": sha, "aliases": aliases, "custom_events": cmap,
            "effects": effects, "missing_v2": False,
            "unresolved": sorted({u.get("code") for e in effects
                                  for u in e.get("unresolved") or ()
                                  if isinstance(u, dict)})}
