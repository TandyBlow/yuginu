"""Card semantic status computation (fixes null semantic_status export)."""
from experiments.circular_v2.r23 import identity as ID
from experiments.circular_v2.r231 import patches


def effect_status(eff):
    st = eff.get("status")
    un = eff.get("unmodeled") or []
    if st in ("partial", "unmodeled", "error") or un:
        return "partial"
    return "ok"


def card_semantic_status(cid):
    """Return per-effect semantic status and a card-level roll-up."""
    patches.install()
    cid = int(cid)
    cs = patches._semantics(cid)
    effs = cs.get("effects") or []
    rows = []
    for e in effs:
        rows.append({
            "eid": e.get("eid"),
            "status": effect_status(e),
            "unmodeled": [u.get("kind") for u in (e.get("unmodeled") or ())],
        })
    explicit = cs.get("status")
    partial = sum(1 for r in rows if r["status"] == "partial")
    if explicit in ("partial", "unmodeled", "error") or partial:
        status = "partial"
    elif not effs and not cs.get("indexed") and not cs.get("v2_present"):
        status = "unsupported"
    else:
        status = "ok"
    ident = cs.get("identity") or {}
    return {
        "cid": cid, "name": ident.get("name") or ID.name(cid),
        "status": status, "effects": rows,
        "effects_total": len(rows), "effects_partial": partial,
        "unmodeled_total": sum(len(r["unmodeled"]) for r in rows),
        "v2_present": bool(cs.get("v2_present")),
        "indexed": bool(cs.get("indexed")),
    }


def fix_rows(rows):
    """Attach computed semantic_status to acceptance-like rows."""
    cache = {}
    out = []
    for r in rows:
        cid = int(r.get("cid")) if r.get("cid") is not None else None
        if cid is not None and cid not in cache:
            cache[cid] = card_semantic_status(cid)
        info = cache.get(cid)
        r2 = dict(r)
        r2["semantic_status"] = info["status"] if info else None
        if info:
            r2["semantic_detail"] = {
                "effects_total": info["effects_total"],
                "effects_partial": info["effects_partial"],
                "unmodeled_total": info["unmodeled_total"],
            }
        out.append(r2)
    return out, cache
