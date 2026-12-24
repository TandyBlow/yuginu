"""Stable boundaries, windows and executable op extraction."""
from . import card_meta as CM
from . import material_rules as MR
from . import op_model as OM

LOC_ZONE = {1: "deck", 2: "hand", 4: "mzone", 8: "szone", 16: "grave",
            32: "removed", 64: "extra", 128: "overlay", 256: "fzone"}


def loc_to_zone(loc):
    try:
        loc = int(loc)
    except Exception:
        return None
    if loc <= 0:
        return None
    if loc & 0x80:
        return "overlay"
    for bit, name in ((0x100, "fzone"), (0x40, "extra"),
                      (0x20, "removed"), (0x10, "grave"), (0x8, "szone"),
                      (0x4, "mzone"), (0x2, "hand"), (0x1, "deck")):
        if loc & bit:
            return name
    return LOC_ZONE.get(loc)
SETTLED = {"CHAIN_END", "CHAIN_SOLVED", "SUMMONED", "SPSUMMONED",
           "FLIP_SUMMONED", "DESTROYED", "DAMAGE", "RECOVER",
           "SENT_TO_GRAVE", "DRAWN", "ADDED_TO_HAND", "BANISHED"}
SELECT_PROMPTS = {"SELECT_CARD", "SELECT_TRIBUTE", "SELECT_RELEASE",
                  "SELECT_SUM", "SELECT_UNSELECT_CARD", "SELECT_UNSELECT",
                  "SELECT_DISFIELD", "SELECT_SPSUMMON_CARD",
                  "SELECT_FUSION", "SELECT_SYNCHRO", "SELECT_XYZ",
                  "SELECT_LINK", "SELECT_MATERIAL"}


def battle_cutoff(trace, viewer):
    for i, s in enumerate(trace.get("steps") or []):
        if s.get("pt") == "SELECT_BATTLECMD":
            return i
        op = s.get("op") or {}
        if op.get("type") in ("attack", "direct_attack") and \
                s.get("player") == viewer:
            return i
    return len(trace.get("steps") or [])


def stable_boundaries(trace, viewer):
    steps = trace.get("steps") or []
    cut = battle_cutoff(trace, viewer)
    out = []
    for i, s in enumerate(steps[:cut]):
        if s.get("retry") or s.get("chain_after") != 0:
            continue
        names = set(s.get("event_names") or [])
        settled = bool(names & SETTLED) or s.get("win") or \
            s.get("post_prompt") in ("SELECT_IDLECMD", "SELECT_BATTLECMD")
        if settled:
            out.append(i)
    return sorted(set(out)), cut


def window_indices(trace, viewer):
    b, cut = stable_boundaries(trace, viewer)
    bounds = [-1] + b
    wins = set()
    for i in range(len(bounds) - 1):
        wins.add((bounds[i], bounds[i + 1]))
    for span in (2, 3):
        for i in range(0, len(bounds) - span):
            wins.add((bounds[i], bounds[i + span]))
    for i in range(1, min(len(bounds), 5)):
        wins.add((-1, bounds[i]))
    for k in (2, 3):
        if len(bounds) > k:
            wins.add((bounds[-1 - k], bounds[-1]))
    # loop-like repeats: identical post_state signature at boundaries
    by_sig = {}
    for idx in b:
        sig = (trace["steps"][idx] or {}).get("post_sig")
        if not sig:
            continue
        if sig in by_sig:
            wins.add((by_sig[sig], idx))
        else:
            by_sig[sig] = idx
    out = sorted(w for w in wins if w[1] > w[0])
    return out, {"boundaries": bounds, "battle_cut": cut,
                 "n_boundaries": len(b)}


def _step_cards(s):
    out = []
    for c in (s.get("cards") or []):
        if c.get("code") is not None:
            out.append({"code": c.get("code"), "player": c.get("player"),
                        "location": c.get("location")})
    return out


def infer_generic_role(step, viewer):
    if step.get("pt") not in SELECT_PROMPTS:
        return None
    chosen = [c for c in _step_cards(step) if c["player"] == viewer]
    if not chosen:
        return None
    locs = {c["location"] for c in chosen}
    if len(locs) != 1:
        return None
    loc = next(iter(locs))
    if loc == 1:
        return None
    codes, alt_set = set(), set()
    for c in chosen:
        codes.add(c["code"])
        alt_set.add(c["code"])
    for alt in step.get("alt") or []:
        for c in alt.get("cards") or []:
            if c.get("code") is not None and c.get("player") == viewer and \
                    c.get("location") == loc:
                alt_set.add(int(c["code"]))
    if len(alt_set) < 2:
        return None
    inter = None
    for code in alt_set:
        pats = {p for p in CM.patterns(code) if not p.startswith("card:")}
        inter = pats if inter is None else (inter & pats)
    zone = loc_to_zone(loc) or "unknown"
    inter = set(inter or set()) | {f"zone:{zone}"}
    return {
        "location": loc, "zone": zone,
        "patterns": sorted(inter), "count": len(chosen),
        "at_least": False,
        "evidence": {"source": "legal_alternatives",
                     "n_alts": len(step.get("alt") or []),
                     "distinct_codes": len(alt_set)},
    }


def _material_roles(trace, a, b, viewer, ops):
    steps = trace.get("steps") or []
    out = {}
    for op in ops:
        if op.get("type") != "spsummon" or not op.get("codes"):
            continue
        code = op["codes"][0]
        cards = op.get("cards") or []
        if not cards or cards[0].get("location") != 64:
            continue
        mat = MR.parse_materials(code)
        if not mat or len(mat.get("parts") or []) != 1:
            continue
        i = op["step_i"]
        mats = []
        for j in range(i + 1, b + 1):
            s = steps[j]
            if s.get("player") == viewer and s.get("pt") == "SELECT_IDLECMD":
                break
            if s.get("player") != viewer or s.get("pt") not in SELECT_PROMPTS:
                continue
            cs = [c for c in _step_cards(s) if c["player"] == viewer]
            if cs and all(c["location"] == 4 for c in cs):
                mats.append((j, cs))
        if not mats:
            continue
        used = sum(len(cs) for _, cs in mats)
        req = MR.generic_material_req(mat, used_count=used)[0]
        for j, cs in mats:
            out[j] = {
                "location": 4, "zone": "mzone",
                "patterns": req["patterns"] + ["zone:mzone"],
                "count": len(cs), "at_least": False,
                "material_rule": mat,
                "material_used_total": used,
                "evidence": {"source": "card_text_rule",
                             "text": mat.get("text")},
            }
    return out


def ops_from_window(trace, a, b, viewer):
    steps = trace.get("steps") or []
    raw = []
    for i in range(a + 1, b + 1):
        s = steps[i]
        if s.get("player") != viewer or s.get("n_legal", 0) <= 1:
            continue
        op = dict(s.get("op") or {})
        t = op.get("type")
        if OM.is_pass_op(op) or t in ("attack", "direct_attack"):
            continue
        if s.get("pt") in ("SELECT_BATTLECMD", "SELECT_ATTACK"):
            continue
        op["step_i"] = i
        op["cards"] = _step_cards(s)
        raw.append(op)
    overrides = _material_roles(trace, a, b, viewer, raw)
    for op in raw:
        s = steps[op["step_i"]]
        role = overrides.get(op["step_i"]) or infer_generic_role(s, viewer)
        if role:
            op["role"] = role
    return raw
