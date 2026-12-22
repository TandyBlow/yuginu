"""Hybrid merge of raw-Lua and V2-only semantic facts."""


def _sel_score(sel):
    if not sel:
        return -1000
    f = sel.get("filter") or {}
    nkeys = sum(1 for k, v in f.items()
                if k not in ("locations", "raw_text") and
                v not in (None, 0, (), []))
    return len(sel.get("locations") or ()) * 10 - nkeys


def _merge_effect(a, b):
    out = dict(a)
    for k in ("actions", "positions"):
        vals = list(a.get(k) or ())
        for x in b.get(k) or ():
            if x not in vals:
                vals.append(x)
        out[k] = vals
    for k in ("self_return", "self_summon", "self_to_extra",
              "condition_requires_center", "trigger_exclude_self",
              "trigger_self_only", "requires_emz_empty", "lp_gate"):
        out[k] = bool(a.get(k) or b.get(k))
    if out.get("trigger_event_filter") is None:
        out["trigger_event_filter"] = b.get("trigger_event_filter")
    for k in ("event", "level_change", "desc_idx", "count_limit",
              "count_limit_group", "faceup", "cost_detach"):
        if out.get(k) is None or (k == "faceup" and k not in a):
            out[k] = b.get(k)
    if _sel_score(b.get("selection")) > _sel_score(a.get("selection")):
        out["selection"] = b.get("selection")
    if not a.get("cost") and b.get("cost"):
        out["cost"] = b.get("cost")
    if not out.get("source_locations"):
        out["source_locations"] = list(b.get("source_locations") or ())
    cov_a = a.get("coverage") or {}
    cov_b = b.get("coverage") or {}
    out["coverage"] = {k: bool(cov_a.get(k) or cov_b.get(k))
                       for k in set(cov_a) | set(cov_b)}
    out["unknown"] = sorted(set(a.get("unknown") or ()) &
                            set(b.get("unknown") or ()))
    locks = list(a.get("applies_locks") or ())
    for x in b.get("applies_locks") or ():
        if x not in locks:
            locks.append(x)
    if locks:
        out["applies_locks"] = locks
    return out


def _merge_procedure(a, b):
    a, b = a or {}, b or {}
    if not a.get("method"):
        return dict(b) if b else a
    if not b.get("method"):
        return dict(a)
    out = dict(a)
    if a.get("known") and b.get("known"):
        out["unknown"] = sorted(set(a.get("unknown") or ()) &
                                set(b.get("unknown") or ()))
    else:
        out["unknown"] = sorted(set(a.get("unknown") or ()) |
                                set(b.get("unknown") or ()))
    for k, v in b.items():
        if k in ("unknown", "known", "method"):
            continue
        if out.get(k) in (None, [], (), "") and v not in (None, [], (), ""):
            out[k] = v
    out["known"] = bool(a.get("known") or b.get("known"))
    return out


def merge_facts(raw, v2):
    if raw.get("missing_source"):
        out = dict(v2)
        out["missing_sources"] = ["raw_lua"]
        return out
    if v2.get("missing_source"):
        out = dict(raw)
        out["missing_sources"] = ["v2"]
        out["missing_v2"] = True
        return out
    by_id = {e["id"]: dict(e) for e in v2.get("effects", ())}
    order = [e["id"] for e in v2.get("effects", ())]
    for e in raw.get("effects", ()):
        if e["id"] in by_id:
            by_id[e["id"]] = _merge_effect(by_id[e["id"]], e)
        else:
            by_id[e["id"]] = dict(e)
            order.append(e["id"])
    effects = [by_id[i] for i in order]

    def _lkey(x):
        return tuple(sorted((k, str(v)) for k, v in x.items()
                            if k != "raw"))
    locks = {"static": list(v2["locks"].get("static", ())),
             "unknown": list(v2["locks"].get("unknown", ()))}
    for k in ("static", "unknown"):
        seen = {_lkey(x) for x in locks[k]}
        for x in raw["locks"].get(k, ()):
            if _lkey(x) not in seen:
                seen.add(_lkey(x))
                locks[k].append(x)
    locks["all"] = locks["static"] + locks["unknown"]
    return {
        "id": raw["id"], "db": raw.get("db") or v2.get("db"),
        "effects": effects,
        "self_special": v2.get("self_special") or raw.get("self_special"),
        "procedure": _merge_procedure(v2.get("procedure"), raw.get("procedure")),
        "locks": locks, "raw_has_script": raw.get("raw_has_script", False),
        "missing_source": False, "source": "hybrid",
        "level_changes": [{"effect_id": f["id"], **f["level_change"]}
                          for f in effects if f.get("level_change")],
        "center_required_effects": [
            f["id"] for f in effects if f.get("condition_requires_center")],
        "unknown": sorted(set(raw.get("unknown") or ()) &
                          set(v2.get("unknown") or ())),
        "sources": ["raw_lua", "v2"],
    }
