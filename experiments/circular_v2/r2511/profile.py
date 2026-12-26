"""Inert-aware terminal capability profile (R25.11).

Reuses r25102.capabilities classification, but legal_now and potential rows
only count cost options that respect the inert-card policy (strict fillers
cannot pay costs; cost_only fillers can only pay hand-zone costs).
"""
from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r2510 import forward_costs as FC

from experiments.circular_v2.r25102 import capabilities as CAP

TAG_PREFIXES = ("removal:", "grave:", "negate:", "hand:", "lock:",
                "protect:", "value:")


def _costs_ok(st, pool, cid, act, src, opts, inert, mode):
    if not inert:
        try:
            return bool(FC.cost_options(st, pool, cid, act, src, opts))
        except Exception:
            return False
    try:
        options = FC.cost_options(st, pool, cid, act, src, opts)
    except Exception:
        return False
    for _ns, refs in options:
        ok = True
        for r in refs or ():
            c = r.get("cid")
            if c is None or int(c) not in inert:
                continue
            if mode == "strict":
                ok = False
                break
            if str(r.get("zone") or "").upper() != "HAND":
                ok = False
                break
        if ok:
            return True
    return False


def checked_moves(st, pool, opts):
    inert = set(int(x) for x in (opts.get("inert_cids") or ()))
    mode = opts.get("inert_mode")
    out = []
    for m in CAP.legal_moves(st, pool, opts):
        tag = m.get("tag")
        if tag in ("action", "trigger"):
            cid = int(m.get("card") or 0)
            act = None
            if tag == "action":
                act = next((a for a in pool.actions(cid)
                            if a.get("eid") == m.get("effect")), None)
            else:
                act = next((a for a in pool.actions(cid)
                            if a.get("eid") == m.get("effect")), None)
            if act is None or not _costs_ok(st, pool, cid, act, m.get("zone"),
                                            opts, inert, mode):
                continue
        out.append(m)
    return out


def _potential(st, pool, opts):
    inert = set(int(x) for x in (opts.get("inert_cids") or ()))
    mode = opts.get("inert_mode")
    o = dict(opts)
    o["allow_external"] = True
    out = []
    for cid, act, src, status in CAP.potential_effects(pool, st, o):
        if _costs_ok(st, pool, cid, act, src, o, inert, mode):
            out.append((cid, act, src, status))
    return out


def state_profile(pool, st, opts):
    moves = checked_moves(st, pool, opts)
    legal_keys = {}
    for m in moves:
        if m.get("card") is not None and m.get("effect") is not None:
            legal_keys[(int(m["card"]), m["effect"])] = True
    pot = _potential(st, pool, opts)
    rows = []
    for cid, act, src, _status in pot:
        lk = bool(legal_keys.get((int(cid), act.get("eid"))))
        r = CAP._effect_row(pool, cid, act, src, legal_keys, st, opts,
                            status="legal_now" if lk else "conditional")
        r["legal_now"] = lk
        rows.append(r)
    for r in CAP.static_rows(pool, st):
        rows.append({"cid": r["cid"], "name": r["name"], "eid": "static",
                     "kind": "static", "zone": r["zone"], "timing": "static",
                     "tags": list(r["tags"]), "legal_now": True,
                     "status": "static", "hopt": None,
                     "requires_opponent_window": False})
    units, legal_units, cond_units, static_units = {}, {}, {}, {}
    seen = set()
    beh = {}
    for r in rows:
        rel = [t for t in r["tags"] if t.startswith(TAG_PREFIXES)]
        if not rel:
            continue
        key = r["hopt"] or "no-hopt:%d:%s" % (r["cid"], r["eid"])
        b = beh.setdefault(key, {"status": set(), "tags": set()})
        b["status"].add(r["status"])
        b["tags"].update(rel)
        for tag in rel:
            if (tag, key) in seen:
                continue
            seen.add((tag, key))
            units[tag] = units.get(tag, 0) + 1
            if r["status"] in ("legal_now", "pending"):
                legal_units[tag] = legal_units.get(tag, 0) + 1
            elif r["status"] == "static":
                static_units[tag] = static_units.get(tag, 0) + 1
            else:
                cond_units[tag] = cond_units.get(tag, 0) + 1
    cats = {"removal": ("removal:",), "grave": ("grave:",),
            "negate": ("negate:",), "hand": ("hand:",),
            "lock": ("lock:",), "protect": ("protect:",),
            "value": ("value:",),
            "disruption": ("removal:", "grave:", "negate:", "hand:",
                           "lock:")}
    bcounts = {"legal": 0, "conditional": 0, "static": 0, "total": 0,
               "categories": {}}
    for cat, prefs in cats.items():
        row = {"legal": 0, "conditional": 0, "static": 0, "total": 0}
        for _key, b in beh.items():
            tags = b["tags"]
            if not any(t.startswith(prefs) for t in tags):
                continue
            if b["status"] & {"legal_now", "pending"}:
                row["legal"] += 1
            elif "static" in b["status"]:
                row["static"] += 1
            else:
                row["conditional"] += 1
            row["total"] += 1
        bcounts["categories"][cat] = row
        if cat != "disruption":
            for k in ("legal", "conditional", "static", "total"):
                bcounts[k] += row[k]
    return {"units": {"total": units, "legal": legal_units,
                      "conditional": cond_units, "static": static_units},
            "behavior": bcounts,
            "legal_move_count": len(moves),
            "legal_moves": [{"tag": m.get("tag"), "card": m.get("card"),
                             "effect": m.get("effect"),
                             "target": m.get("target"), "kind": m.get("kind")}
                            for m in moves]}


def light_fiend_grave_count(st):
    n = 0
    for cid, cnt in st["grave"].items():
        m = C.meta(int(cid))
        if C.is_monster(int(cid)) and int(m.get("attribute") or 0) == 16 \
                and int(m.get("race") or 0) == 8:
            n += int(cnt)
    return n


def profile_features(pool, st, opts):
    p = state_profile(pool, st, opts)
    atk = sum(int(C.meta(c).get("atk") or 0) for c in st["field"])
    u = p["units"]
    return {
        "units_total": dict(sorted(u["total"].items())),
        "units_legal": dict(sorted(u["legal"].items())),
        "units_conditional": dict(sorted(u["conditional"].items())),
        "units_static": dict(sorted(u["static"].items())),
        "behavior": p["behavior"],
        "normal_unused": (not bool(st["normal_used"])),
        "hand_remaining": int(sum(int(v) for v in st["hand"].values())),
        "field_count": int(sum(int(v) for v in st["field"].values())),
        "grave_count": int(sum(int(v) for v in st["grave"].values())),
        "grave_light_fiends": light_fiend_grave_count(st),
        "attack": int(atk),
        "lethal_8000": bool(atk >= 8000),
        "legal_move_count": int(p["legal_move_count"]),
    }
