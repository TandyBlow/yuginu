"""Assemble V2 effects into generic requirement/provision atoms."""
import json

from . import common
from . import v2_ast as A
from . import v2_effects as VE
from . import v2_filters as F
from . import v2_groups as G
from . import v2_handlers as H
from .v2_filters import load_constants
from .extract_sem_helpers import (_build_custom_map,
                                  _self_locations, _exists_req)
from .extract_semantics import _effect_semantics



def _handler_fn(effect, role, ctx):
    ref = (effect.get("handlers") or {}).get(role)
    if not ref:
        return None, None
    fn = ctx["resolve_fn"](ref)
    return fn, ref


def _analyse_effect(eff, ctx, meta):
    res = {}
    for role in ("condition", "cost", "target", "operation", "value"):
        fn, ref = _handler_fn(eff, role, ctx)
        if ref and fn is None:
            res[role] = {"missing": True, "ref": ref}
        elif fn is not None:
            res[role] = H.analyze_role(role, fn, ctx, eff)
        else:
            res[role] = None
    return res














def _inherit_parent_requirements(effects):
    """Created effects (e1@fn) inherit requirements of the effect calling fn."""
    by_fn = {}
    for eff in effects:
        for role in ("operation", "target", "condition", "cost", "value"):
            ref = (eff.get("handlers") or {}).get(role) or ""
            tail = ref.rsplit(".", 1)[-1]
            if tail:
                by_fn.setdefault(tail, eff.get("effect_id"))
    for eff in effects:
        eid = str(eff.get("effect_id") or "")
        if "@" not in eid:
            continue
        parent_id = by_fn.get(eid.split("@", 1)[1])
        parent = next((e for e in effects
                        if e.get("effect_id") == parent_id and e is not eff),
                      None)
        if not parent:
            continue
        have = {json.dumps(r, sort_keys=True, default=str)
                for r in eff["requirements"]}
        for r in parent["requirements"]:
            if r.get("kind") in ("exists_card", "self_location", "trap_ready",
                                 "cost", "phase", "event"):
                key = json.dumps(r, sort_keys=True, default=str)
                if key not in have:
                    inherited = dict(r)
                    inherited["inherited_from"] = parent_id
                    eff["requirements"].append(inherited)
                    have.add(key)


def extract_card(conn, cid, lib_funcs, consts, meta=None):
    row = conn.execute(
        "select json,status,unexplained,rt_det,sha256 from v2_script "
        "where path=?", (f"script/c{int(cid)}.lua",)).fetchone()
    meta = meta or common.card_meta(cid)
    if not row:
        return {"card_id": int(cid), "meta": meta, "missing_v2": True,
                "effects": [], "atoms": [], "unresolved": ["missing_v2"]}
    doc = json.loads(row[0])
    flat, aliases = VE.flatten_effects(doc, cid)
    ctx = H.make_ctx(doc, lib_funcs, consts, cid)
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
        rec["analysis"] = {
            r: {k: v for k, v in (an.get(r) or {}).items()
                if k in ("constraints", "predicates", "feasibility_constraints",
                         "feasibility_predicates", "target_constraints",
                         "costs", "ops", "choices", "missing", "ref")}
            for r in ("condition", "target", "cost", "operation", "value")
            if an.get(r) is not None}
        effects.append(rec)
    _inherit_parent_requirements(effects)
    card = {
        "card_id": int(cid), "meta": meta,
        "path": f"script/c{int(cid)}.lua",
        "v2_status": row[1], "unexplained": row[2], "rt_det": row[3],
        "v2_sha256": row[4], "aliases": aliases,
        "custom_events": cmap, "effects": effects,
        "missing_v2": False,
    }
    card["unresolved"] = sorted({u.get("code") if isinstance(u, dict) else u
                                 for e in effects for u in e["unresolved"]})
    return card


def extract_all(conn, cids, progress=None):
    libs = A.load_libs(conn)
    consts = load_constants(conn)
    out = []
    for i, cid in enumerate(cids):
        try:
            out.append(extract_card(conn, cid, libs, consts))
        except Exception as exc:
            out.append({"card_id": int(cid), "error":
                        f"{type(exc).__name__}: {exc}", "effects": []})
        if progress and (i + 1) % progress == 0:
            print(f"extract_v2 {i + 1}/{len(cids)}", flush=True)
    return out
