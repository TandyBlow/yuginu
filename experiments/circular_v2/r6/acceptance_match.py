"""Post-search terminal matching helpers for R6 acceptance."""
ZONES = ("field", "szone", "hand", "grave", "removed", "overlay")


def _term_codes(t):
    st = t.get("state") or {}
    feats = t.get("features") or {}
    field = [e["code"] for e in (st.get("field_entries") or ())]
    if not field:
        field = list(feats.get("field_codes") or ())
    out = {
        "field": set(field),
        "szone": set(st.get("szone_codes") or feats.get("szone_codes") or ()),
        "hand": set(st.get("hand_codes") or feats.get("hand_codes") or ()),
        "grave": set(st.get("grave_codes") or feats.get("grave_codes") or ()),
        "removed": set(st.get("removed_codes") or feats.get("removed_codes") or ()),
        "overlay": set(feats.get("overlay_codes") or ()),
    }
    out["any"] = set().union(*(out[z] for z in ZONES))
    out["activated"] = set()
    for a in feats.get("activated") or ():
        if isinstance(a, (list, tuple)) and a and isinstance(a[0], int):
            out["activated"].add(a[0])
    return out


def _match_spec(t, req):
    z = _term_codes(t)
    for zone, need in req.items():
        if not set(need).issubset(z.get(zone, set())):
            return False
    return True


def _match_any(t, codes, zone=None):
    z = _term_codes(t)
    if zone:
        return bool(set(codes) & z.get(zone, set()))
    return bool(set(codes) & z["any"])


def _scan_run(run, req):
    hits = [t for t in run.get("terminals", ()) if _match_spec(t, req)]
    examples = [{"state_hash": t.get("state_hash"),
                 "prefix_len": t.get("prefix_len"),
                 "prefix_sha256": t.get("prefix_sha256"),
                 "state": t.get("state"),
                 "features": {k: t.get("features", {}).get(k) for k in
                              ("activation_count", "field_codes", "szone_codes",
                               "hand_codes", "grave_codes", "removed_codes",
                               "overlay_codes", "activated")}
                 } for t in hits[:2]]
    return {"terminals_total": len(run.get("terminals", ())),
            "matched_count": len(hits), "examples": examples,
            "found": bool(hits)}


def _item(label, reqs, runs_data, run_keys, evidence=None):
    per_run = {}
    for k in run_keys:
        run = runs_data.get(k)
        if run is None:
            continue
        best = None
        for req in reqs:
            r = _scan_run(run, req)
            if best is None or r["matched_count"] > best["matched_count"]:
                best = r
                best["requirement"] = req
        per_run[k] = best
    found = any(v and v["found"] for v in per_run.values())
    return {"item": label, "requirements": reqs, "runs": per_run,
            "found_any": found,
            "dimensions": {
                "field_exists": found,
                "activation_conditions": (evidence or {}).get("activation_conditions"),
                "legal_window": (evidence or {}).get("legal_window"),
                "effect_resolves": (evidence or {}).get("effect_resolves"),
                "co_usable_same_duel": (evidence or {}).get("co_usable_same_duel"),
            }}


def _run_keys(runs_data, group=None, deck=None, key_prefix=None):
    out = []
    for k, r in runs_data.items():
        if group and r.get("group") != group:
            continue
        if deck and r.get("deck") != deck:
            continue
        if key_prefix and not k.startswith(key_prefix):
            continue
        out.append(k)
    return sorted(out)
