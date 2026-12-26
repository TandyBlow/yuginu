"""Auto-extracted monotone terminal conditions (no utility weights)."""
PREFIXES = ("removal", "grave", "negate", "hand", "lock", "protect", "value",
            "disruption")
BEH_STATUS = ("legal", "conditional", "static", "total")


def discover_spec(samples):
    tags = set()
    mx_total, mx_legal = {}, {}
    beh = {st: 0 for st in BEH_STATUS}
    cats = {c: {st: 0 for st in BEH_STATUS} for c in PREFIXES}
    max_hand = max_field = max_glf = 0
    for f in samples:
        for t, n in (f.get("units_total") or {}).items():
            tags.add(t)
            mx_total[t] = max(mx_total.get(t, 0), int(n))
        for t, n in (f.get("units_legal") or {}).items():
            mx_legal[t] = max(mx_legal.get(t, 0), int(n))
        b = f.get("behavior") or {}
        for st in BEH_STATUS:
            beh[st] = max(beh[st], int(b.get(st, 0)))
        for c in PREFIXES:
            row = (b.get("categories") or {}).get(c) or {}
            for st in BEH_STATUS:
                cats[c][st] = max(cats[c][st], int(row.get(st, 0)))
        max_hand = max(max_hand, int(f.get("hand_remaining", 0)))
        max_field = max(max_field, int(f.get("field_count", 0)))
        max_glf = max(max_glf, int(f.get("grave_light_fiends", 0)))
    return {"tags": sorted(tags), "mx_total": mx_total, "mx_legal": mx_legal,
            "beh": beh, "cats": cats, "max_hand": max_hand,
            "max_field": max_field, "max_glf": max_glf}


def condition_index(spec):
    keys = ["expand", "normal_unused", "lethal"]
    tags = spec["tags"]
    for t in tags:
        keys += ["reach:" + t, "legal:" + t,
                 "normal_reach:" + t, "normal_legal:" + t]
        for k in range(2, int(spec["mx_total"].get(t, 0)) + 1):
            keys.append("total_ge:%s:%d" % (t, k))
        for k in range(2, int(spec["mx_legal"].get(t, 0)) + 1):
            keys.append("legal_ge:%s:%d" % (t, k))
    for t1 in tags:
        for t2 in tags:
            if t1 < t2:
                keys.append("joint_reach:%s+%s" % (t1, t2))
                keys.append("joint_legal:%s+%s" % (t1, t2))
    for k in range(1, int(spec["max_hand"]) + 1):
        keys.append("hand_ge:%d" % k)
    for k in range(1, int(spec["max_field"]) + 1):
        keys.append("field_ge:%d" % k)
    for k in range(1, int(spec["max_glf"]) + 1):
        keys.append("grave_lf_ge:%d" % k)
    for st in BEH_STATUS:
        for k in range(1, int(spec["beh"][st]) + 1):
            keys.append("beh_%s_ge:%d" % (st, k))
    for c in PREFIXES:
        for st in ("legal", "total"):
            for k in range(1, int(spec["cats"][c][st]) + 1):
                keys.append("cat_%s_%s_ge:%d" % (c, st, k))
    for k in range(1, int(spec["max_hand"]) + 1):
        for t in tags:
            keys.append("hand_ge_reach:%d:%s" % (k, t))
            keys.append("hand_ge_legal:%d:%s" % (k, t))
    for k in range(1, int(spec["beh"]["total"]) + 1):
        keys.append("hand_ge_beh_equal")
    idx = {}
    for i, k in enumerate(keys):
        idx[k] = i
    return {"keys": keys, "idx": idx, "spec": spec}


def feature_mask(f, expanded, cidx):
    """Return (satisfied_mask, satisfied_keys_subset) quickly from features."""
    idx = cidx["idx"]
    keys = []
    if expanded:
        keys.append("expand")
    if f.get("normal_unused"):
        keys.append("normal_unused")
    if f.get("lethal_8000"):
        keys.append("lethal")
    ut = f.get("units_total") or {}
    ul = f.get("units_legal") or {}
    for t, n in ut.items():
        n = int(n)
        if n >= 1:
            keys.append("reach:" + t)
            if f.get("normal_unused"):
                keys.append("normal_reach:" + t)
        for k in range(2, n + 1):
            keys.append("total_ge:%s:%d" % (t, k))
    for t, n in ul.items():
        n = int(n)
        if n >= 1:
            keys.append("legal:" + t)
            if f.get("normal_unused"):
                keys.append("normal_legal:" + t)
        for k in range(2, n + 1):
            keys.append("legal_ge:%s:%d" % (t, k))
    present = sorted(ut.keys())
    for i, t1 in enumerate(present):
        if ul.get(t1, 0) >= 1:
            for t2 in present[i + 1:]:
                if ul.get(t2, 0) >= 1:
                    keys.append("joint_legal:%s+%s" % (t1, t2))
        for t2 in present[i + 1:]:
            keys.append("joint_reach:%s+%s" % (t1, t2))
    h = int(f.get("hand_remaining", 0))
    fc = int(f.get("field_count", 0))
    gl = int(f.get("grave_light_fiends", 0))
    for k in range(1, h + 1):
        keys.append("hand_ge:%d" % k)
    for k in range(1, fc + 1):
        keys.append("field_ge:%d" % k)
    for k in range(1, gl + 1):
        keys.append("grave_lf_ge:%d" % k)
    b = f.get("behavior") or {}
    for st in BEH_STATUS:
        for k in range(1, int(b.get(st, 0)) + 1):
            keys.append("beh_%s_ge:%d" % (st, k))
    for c in PREFIXES:
        row = (b.get("categories") or {}).get(c) or {}
        for st in ("legal", "total"):
            for k in range(1, int(row.get(st, 0)) + 1):
                keys.append("cat_%s_%s_ge:%d" % (c, st, k))
    for k in range(1, h + 1):
        for t in present:
            keys.append("hand_ge_reach:%d:%s" % (k, t))
            if ul.get(t, 0) >= 1:
                keys.append("hand_ge_legal:%d:%s" % (k, t))
    if h >= 1 and int(b.get("total", 0)) >= 1:
        keys.append("hand_ge_beh_equal")
    mask = 0
    known = []
    for k in keys:
        i = idx.get(k)
        if i is not None:
            mask |= (1 << i)
            known.append(k)
    return mask


def coord_vector(f):
    """Monotone coordinate dict for dominance comparisons."""
    out = {"normal_unused": int(bool(f.get("normal_unused"))),
           "hand_remaining": int(f.get("hand_remaining", 0)),
           "field_count": int(f.get("field_count", 0)),
           "grave_light_fiends": int(f.get("grave_light_fiends", 0)),
           "attack": int(f.get("attack", 0)),
           "lethal_8000": int(bool(f.get("lethal_8000"))),
           "legal_move_count": int(f.get("legal_move_count", 0))}
    for t, n in (f.get("units_total") or {}).items():
        out["total:" + t] = int(n)
    for t, n in (f.get("units_legal") or {}).items():
        out["legal:" + t] = int(n)
    b = f.get("behavior") or {}
    for st in BEH_STATUS:
        out["beh:" + st] = int(b.get(st, 0))
    for c in PREFIXES:
        row = (b.get("categories") or {}).get(c) or {}
        for st in ("legal", "total"):
            out["cat:%s:%s" % (c, st)] = int(row.get(st, 0))
    return out


def dominates_vec(a, b):
    """True if coordinate dict a >= b on every key and > on one."""
    if not a or not b:
        return False
    keys = set(a) | set(b)
    strict = False
    for k in keys:
        va, vb = a.get(k, 0), b.get(k, 0)
        if va < vb:
            return False
        if va > vb:
            strict = True
    return strict
