"""Forward extra-deck summon target search and application."""
from collections import Counter, defaultdict

from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r251 import procedures as PR

from . import equip as EQ, extra as EX, forward_moves as FM, semantics as SM, sp_once as SPO, state as ST
from .forward_rules import _snap


def _proc_groups(pool):
    g = getattr(pool, "_proc_groups", None)
    if g is not None:
        return g
    g = {"xyz": defaultdict(list), "link": [], "synchro": [],
         "contact_fusion": []}
    for cid in pool.extra:
        spec = PR.procedure(cid)
        k = spec.get("kind")
        if k == "xyz" and isinstance(spec.get("level"), int):
            g["xyz"][spec["level"]].append((cid, spec))
        elif k == "link":
            g["link"].append((cid, spec))
        elif k == "synchro":
            g["synchro"].append((cid, spec))
        elif k == "contact_fusion":
            g["contact_fusion"].append((cid, spec))
    setattr(pool, "_proc_groups", g)
    return g


def _field_ents(st):
    ents = []
    for cid, n in st["field"].items():
        for _ in range(int(n)):
            ents.append({"cid": int(cid), "zone": "field"})
    for e in st["symbolic"]["field"]:
        ents.append({"cid": None, "zone": "field", "filter": e.get("filter") or {},
                     "sym": e})
    return ents


def _extra_targets(pool, st, opts):
    groups = _proc_groups(pool)
    field = _field_ents(st)
    if not field:
        return []
    extra_pool = opts.get("extra_pool")
    extra_avail = opts.get("extra_avail")
    blocked = any(l.get("kind") == "turn_no_ss" for l in st["locks"])

    def _left(tgt):
        if extra_avail is None:
            return True
        n = extra_avail.get(tgt, extra_avail.get(str(tgt), 0))
        return int(n) > int(st["extra_req"].get(tgt, 0))

    if blocked:
        return []
    stats = st["flags"].setdefault("extra_stats", {})
    out = []
    lv_counts = Counter()
    for e in field:
        if e["cid"] is not None:
            lv_counts[C.level(e["cid"])] += 1
    for rank, targets in groups["xyz"].items():
        for tgt, spec in targets:
            if extra_pool and tgt not in extra_pool:
                continue
            if not _left(tgt):
                continue
            if extra_avail is None and (
                    st["extra_req"].get(tgt, 0) > 0 or st["field"].get(tgt, 0) > 0):
                continue
            if EX.summon_blocked(tgt):
                continue
            cnt = int(spec.get("count") or 2)
            cands = [e for e in field if e["cid"] is not None and
                     C.level(e["cid"]) == rank and
                     pool.matches(e["cid"], spec.get("filter") or {})]
            if len(cands) < cnt:
                continue
            stats["xyz_checked"] = stats.get("xyz_checked", 0) + 1
            for combo in EX.procedure_combos(pool, tgt, st, ["FIELD"], cap=1):
                out.append(("xyz", tgt, combo))
    tuner_lv = sorted({C.level(e["cid"]) for e in field
                       if e["cid"] is not None and C.is_tuner(e["cid"])})
    non_lv = [C.level(e["cid"]) for e in field
              if e["cid"] is not None and not C.is_tuner(e["cid"])]
    sums = {0}
    for lv in non_lv:
        sums |= {s + lv for s in sums}
    feat_lv = {t + s for t in tuner_lv for s in sums}
    for tgt, spec in groups["synchro"]:
        if extra_pool and tgt not in extra_pool:
            continue
        if not _left(tgt):
            continue
        if extra_avail is None and (
                st["extra_req"].get(tgt, 0) > 0 or st["field"].get(tgt, 0) > 0):
            continue
        if EX.summon_blocked(tgt):
            continue
        if C.level(tgt) not in feat_lv:
            continue
        stats["synchro_checked"] = stats.get("synchro_checked", 0) + 1
        for combo in EX.procedure_combos(pool, tgt, st, ["FIELD"], cap=1):
            out.append(("synchro", tgt, combo))
    max_link = sum(max(1, C.level(e["cid"])) if e["cid"] is not None and
                   (C.type_bits(e["cid"]) & C.TYPE_LINK) else 1 for e in field)
    lk_cands = []
    for tgt, spec in groups["link"]:
        if extra_pool and tgt not in extra_pool:
            continue
        if not _left(tgt):
            continue
        if extra_avail is None and (
                st["extra_req"].get(tgt, 0) > 0 or st["field"].get(tgt, 0) > 0):
            continue
        if EX.summon_blocked(tgt):
            continue
        r = C.level(tgt)
        if not (1 <= r <= max_link):
            continue
        filt = spec.get("filter") or {}
        if filt and not any(EX.material_ok(pool, e, {"filter": filt})
                            for e in field):
            continue
        req = EX._desc_link_req(tgt)
        if req and not any(EX.material_ok_raw(e, req) for e in field):
            continue
        dreq = EX.parse_link_desc(tgt)
        if dreq:
            cmin = max(int(spec.get("min") or 1),
                       int(dreq.get("count_min") or 1))
            if len(field) < cmin:
                continue
            alts = dreq.get("alts") or [{}]
            hits = [EX.material_ok_desc(pool, e, alts) for e in field]
            if dreq.get("mode") == "each" and sum(hits) < cmin:
                continue
            if dreq.get("mode") == "any" and not any(hits):
                continue
        lk_cands.append((tgt, spec, r))
    lk_cap = int(opts.get("extra_link_cap", 60))
    lk_cands.sort(key=lambda x: (-FM.useful_score(pool, x[0]), x[2], x[0]))
    stats["link_total"] = len(lk_cands)
    stats["link_truncated"] = max(0, len(lk_cands) - lk_cap)
    for tgt, spec, r in lk_cands[:lk_cap]:
        stats["link_checked"] = stats.get("link_checked", 0) + 1
        for combo in EX.procedure_combos(pool, tgt, st, ["FIELD"], cap=1):
            out.append(("link", tgt, combo))
    for tgt, spec in groups.get("contact_fusion") or ():
        if extra_pool and tgt not in extra_pool:
            continue
        if not _left(tgt):
            continue
        if extra_avail is None and (
                st["extra_req"].get(tgt, 0) > 0 or st["field"].get(tgt, 0) > 0):
            continue
        if EX.summon_blocked(tgt):
            continue
        for combo in EX.procedure_combos(pool, tgt, st,
                                         ["FIELD", "SZONE", "HAND"], cap=1):
            out.append(("contact_fusion", tgt, combo))
    return out


def _extra_apply(st, pool, kind, tgt, refs, opts):
    if tgt not in pool.extra_set:
        return None
    if SPO.blocked(st, tgt):
        return None
    ns = ST.clone(st)
    if not EX.consume_materials(ns, refs):
        return None
    mat_cids = [r.get("cid") for r in refs]
    if kind == "xyz":
        ov = Counter(ns["flags"].get("overlay") or {})
        for r in refs:
            if r.get("cid") is not None:
                ov[int(r["cid"])] += 1
        ns["flags"]["overlay"] = dict(ov)
        ns["flags"].setdefault("xyz_mats", {})[str(int(tgt))] = [
            int(r["cid"]) for r in refs if r.get("cid") is not None]
    else:
        for r in refs:
            cid = r.get("cid")
            if cid is None:
                continue
            cid = int(cid)
            if C.type_bits(cid) & 0x4000:
                continue
            ns["grave"][cid] += 1
            FM._add_event(ns, "TO_GRAVE", cid=cid,
                          frm=str(r.get("zone") or "FIELD").upper(),
                          to="GRAVE", by_effect=kind != "contact_fusion",
                          source=tgt, material=True,
                          cost=(kind == "contact_fusion"))
        if kind == "contact_fusion":
            EQ.prune_equips(ns)
    ns["field"][int(tgt)] += 1
    SPO.mark(ns, tgt)
    ST.add_extra_req(ns, tgt, "extra_summon",
                     "%s召唤 %s" % (kind, SM.brief(tgt)["name"]), extra=True)
    FM._add_event(ns, "SPSUMMON_SUCCESS", cid=tgt, frm="EXTRA", to="FIELD",
                  by_effect=True, source=tgt)
    FM._add_event(ns, "SUMMON_SUCCESS", cid=tgt, frm="EXTRA", to="FIELD",
                  by_effect=True, source=tgt)
    step_op = "contact_fusion" if kind == "contact_fusion" \
        else kind + "_summon"
    step = {"op": step_op, "card": int(tgt), "target": int(tgt),
            "materials": mat_cids,
            "material_slots": [(r.get("sym") or {}).get("slot")
                               if r.get("sym") else None for r in refs]}
    ns["steps"].append(step)
    ns["trace"].append({"kind": "extra", "op": kind, "target": int(tgt),
                        "materials": mat_cids})
    ns["depth"] = int(ns.get("depth", 0)) + 1
    ns["flags"].setdefault("snapshots", []).append(_snap(ns, step["op"], tgt))
    return ns

