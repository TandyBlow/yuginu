"""Hand-mode solver patches: deck-bounded candidates, unlimited caps, inert cards.

All new options are opt-in; callers without opts['deck_avail'] keep the
R25.10.1 formal behaviour.
"""
from collections import Counter

from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r25101 import formal_patch as FP
from experiments.circular_v2.r25101 import formal_moves as FML
from experiments.circular_v2.r2510 import state as ST
from experiments.circular_v2.r2510 import forward_move_common as FMC
from experiments.circular_v2.r2510 import forward_move_ops as FMO
from experiments.circular_v2.r2510 import forward_move_special as FMS
from experiments.circular_v2.r2510 import forward_moves as FM

from experiments.circular_v2.r25102 import decks as DK
from experiments.circular_v2.r25102 import hand_state as HS

MAX = FP.MAX
HAND_CAPS = dict(FP.FORMAL_CAPS)
HAND_CAPS.update({"cost_pick_limit": MAX, "cost_deck_cap": MAX,
                  "cost_deck_choice_cap": MAX, "cost_discard_cap": MAX})

ZONE_FROM_ST = {"GRAVE": "grave", "REMOVED": "banished",
                "BANISHED": "banished", "HAND": "hand",
                "MZONE": "field", "ONFIELD": "field", "FIELD": "field",
                "SZONE": "szone"}


def hand_opts(deck, hand, **over):
    o = FP.formal_opts()
    o.update(HAND_CAPS)
    dav, eav = HS.avail_counters(deck, hand)
    o.update({
        "allow_generic_slots": False, "allow_new_slots": False,
        "max_opening": 0, "allow_external": False, "no_heuristics": True,
        "deck_avail": dav, "extra_avail": eav,
        "extra_pool": sorted(set(int(c) for c in deck.get("extra") or [])),
    })
    for k in ("extra_pool", "extra_cids", "allow_extra"):
        if k in over:
            o[k] = over.pop(k)
    o.update(over)
    if o.get("inert_cids"):
        o["inert_cids"] = {int(x) for x in o["inert_cids"]}
    if o.get("forbid_use"):
        o["forbid_use"] = [dict(x) if isinstance(x, dict) else int(x)
                           for x in o["forbid_use"]]
    return o


class DeckView:
    """Pool restricted to a concrete deck's main and extra contents."""

    def __init__(self, base, deck):
        self.base = base
        self.name = "deckview"
        self.main = sorted(set(int(c) for c in deck["main"]))
        self.extra = sorted(set(int(c) for c in deck.get("extra") or []))
        self.main_set = set(self.main)
        self.extra_set = set(self.extra)
        self.cids = self.main + self.extra
        self._actions = base._actions
        self._feat_cache = base._feat_cache
        self._query_cache = {}
        self.source = "deckview:" + DK.deck_id(deck)

    def actions(self, cid):
        return self.base.actions(cid)

    def feat(self, cid):
        return self.base.feat(cid)

    def matches(self, cid, flt):
        return self.base.matches(cid, flt)

    def query(self, flt, zone="DECK", cap=None):
        z = str(zone or "DECK").upper()
        key = (id(flt), repr(sorted((flt or {}).items(), key=str)), z, cap)
        if key in self._query_cache:
            return list(self._query_cache[key])
        if z in ("EXTRA", "EDECK", "EX"):
            base = self.extra
        elif z in ("MAIN", "DECK"):
            base = self.main
        else:
            base = self.cids
        out = [c for c in base if self.matches(c, flt or {})]
        if cap:
            out = out[:int(cap)]
        self._query_cache[key] = out
        return list(out)


def make_view(pool, deck):
    return DeckView(pool, deck)


def hand_enumerate_targets(pool, flt, st, opts, zone="DECK", cap=None,
                           exclude=(), monster_only=False):
    if opts.get("deck_avail") is None and opts.get("extra_avail") is None:
        return FP.enumerate_targets(pool, flt, st, opts, zone=zone, cap=cap,
                                    exclude=exclude,
                                    monster_only=monster_only)
    excl = {int(x) for x in exclude or ()}
    allowed = opts.get("_allowed_cids")
    allowed = {int(x) for x in allowed} if allowed else None
    z = str(zone or "DECK").upper()
    if z == "DECK":
        dav = opts.get("deck_avail") or {}
        used = st.get("deck_req") or {}
        fdt = {int(x) for x in (opts.get("forbid_deck_cids") or ())}
        base = [c for c in pool.query(flt or {}, zone="DECK")
                if int(c) not in fdt and
                int(dav.get(c, dav.get(str(c), 0))) >
                int(used.get(int(c), 0))]
    elif z == "EXTRA":
        eav = opts.get("extra_avail") or {}
        used = st.get("extra_req") or {}
        fet = {int(x) for x in (opts.get("forbid_extra_cids") or ())}
        base = [c for c in pool.query(flt or {}, zone="EXTRA")
                if int(c) not in fet and
                int(eav.get(c, eav.get(str(c), 0))) >
                int(used.get(int(c), 0))]
    elif z in ZONE_FROM_ST:
        zn = ZONE_FROM_ST[z]
        got = ST.matching_in(st, zn, flt or {}, exclude=excl)
        base = [v for k, v in got if k == "cid"]
    else:
        base = list(pool.query(flt or {}, zone=z))
    allc = sorted({int(c) for c in base
                   if int(c) not in excl and
                   (allowed is None or int(c) in allowed) and
                   (not monster_only or C.is_monster(int(c)))})
    capv = cap if cap is not None else opts.get("target_cap", MAX)
    try:
        capv = int(capv)
    except Exception:
        capv = MAX
    chosen = allc if capv <= 0 else allc[:capv]
    return {"all": allc, "chosen": chosen, "n_total": len(allc),
            "truncated": max(0, len(allc) - len(chosen))}


def _move_ref_cids(mv):
    tag = mv[0]
    if tag == "extra":
        return [r.get("cid") for r in mv[3] or () if r.get("cid") is not None]
    return []


def _forbid_list(opts):
    raw = opts.get("forbid_use")
    out = []
    for x in raw or ():
        if isinstance(x, dict):
            out.append({"cid": int(x["cid"]),
                        "zone": str(x.get("zone") or "any").lower(),
                        "eid": x.get("eid")})
        else:
            out.append({"cid": int(x), "zone": "any", "eid": None})
    return out


def _forbidden_effect(opts, cid, eid):
    fe = opts.get("forbid_effects")
    if not fe:
        return False
    return (int(cid), eid) in fe or (int(cid), str(eid)) in fe or \
        ("%d:%s" % (int(cid), eid)) in fe


def hand_expand(st, pool, opts):
    moves = FML.expand_formal(st, pool, opts)
    inert = opts.get("inert_cids") or set()
    mode = opts.get("inert_mode")
    eav = opts.get("extra_avail")
    fuses = _forbid_list(opts)
    no_emz = bool(opts.get("no_emz"))
    out = []
    seen_mat = {}
    for mv in moves:
        tag = mv[0]
        if tag == "normal":
            cid = int(mv[1])
            if cid in inert and mode in ("strict", "cost_only"):
                continue
            if any(f["cid"] == cid and f["zone"] in ("any", "hand")
                   and f["eid"] is None for f in fuses):
                continue
        elif tag == "extra":
            if no_emz:
                continue
            if opts.get("disable_material_reselect"):
                sig = (mv[1], mv[2],
                       tuple(sorted(int(c) for c in _move_ref_cids(mv))))
                prev = seen_mat.get((mv[1], mv[2]))
                if prev is None:
                    seen_mat[(mv[1], mv[2])] = sig
                elif prev != sig:
                    continue
            if eav is not None:
                tgt = mv[2]
                if int(eav.get(tgt, eav.get(str(tgt), 0))) <= \
                        int(st["extra_req"].get(tgt, 0)):
                    continue
            if mode in ("strict", "cost_only") and any(
                    int(c) in inert for c in _move_ref_cids(mv)):
                continue
            refs = [(r.get("cid"), r.get("zone")) for r in mv[3] or ()]
            if any(f["cid"] == int(c) and f["zone"] in
                   ("any", str(z or "").lower()) for f in fuses for c, z in refs
                   if c is not None and f["eid"] is None):
                continue
        elif tag in ("action", "trigger"):
            cid = int(mv[1]) if tag == "action" else int(mv[2])
            act = mv[2] if tag == "action" else mv[3]
            eid = act.get("eid")
            if _forbidden_effect(opts, cid, eid):
                continue
            if opts.get("no_add_from_deck") and any(
                    ((m.get("op") in ("search", "add_hand") and
                      "DECK" in (m.get("from") or ()) and
                      "HAND" in (m.get("to") or ())) or
                     m.get("op") == "draw")
                    for m in (act.get("moves") or ())):
                continue
            if opts.get("disable_alt_search"):
                blocked = False
                for m in act.get("moves") or ():
                    if m.get("op") != "search":
                        continue
                    flt = m.get("filter") or {}
                    for hc, hn in st["hand"].items():
                        if int(hn) > 0 and pool.matches(int(hc), flt):
                            blocked = True
                            break
                    if blocked:
                        break
                if blocked:
                    continue
            if no_emz and act.get("fusion"):
                continue
            src = mv[3] if tag == "action" else mv[4]
            szn = ZONE_FROM_ST.get(str(src or "").upper(), str(src or "").lower())
            if any(f["cid"] == cid and f["eid"] is None and
                   f["zone"] in ("any", szn) for f in fuses):
                continue
        elif tag == "skip_trigger":
            idx = mv[1]
            pend = st.get("pending") or []
            if 0 <= idx < len(pend):
                cid = int(pend[idx]["cid"])
                eid = pend[idx].get("eid")
            else:
                cid, eid = None, None
            if cid is not None and _forbidden_effect(opts, cid, eid):
                continue
        out.append(mv)
    return out


def _moved_cids(st, ns, cids):
    out = []
    for cid in cids:
        if any(int(st[z].get(cid, 0)) != int(ns[z].get(cid, 0))
               for z in ST.ZONES):
            out.append(int(cid))
    return out


def hand_apply(st, pool, mv, opts):
    dav = opts.get("deck_avail")
    eav = opts.get("extra_avail")
    if dav is None and eav is None:
        return FML.apply_move_formal(st, pool, mv, opts)
    dav = dav or Counter()
    eav = eav or Counter()
    inert = set(int(x) for x in (opts.get("inert_cids") or ()))
    mode = opts.get("inert_mode")
    fuses = _forbid_list(opts)
    field_cap = int(opts.get("field_cap", 6))
    results = FML.apply_move_formal(st, pool, mv, opts)
    out = []
    for ns in results:
        if not HS.state_valid(ns, dav, eav, field_cap=field_cap):
            continue
        if fuses and ns.get("steps"):
            bad = False
            for f in fuses:
                if f.get("eid") is not None:
                    continue
                cid, zone = f["cid"], f["zone"]
                zones = (list(ST.ZONES) if zone == "any" else
                         ([zone] if zone in ST.ZONES else []))
                if any(int(ns[z].get(cid, 0)) < int(st[z].get(cid, 0))
                       for z in zones):
                    bad = True
                    break
            if bad:
                continue
        if inert and mode in ("strict", "cost_only") and ns.get("steps"):
            step = ns["steps"][-1]
            moved = _moved_cids(st, ns, inert)
            if moved:
                if mode == "strict":
                    continue
                cost_cids = {int(c["cid"]) for c in (step.get("costs") or ())
                             if c.get("cid") is not None}
                disc_cids = {int(c) for c in (step.get("discard") or ())
                             if c is not None}
                mat_cids = {int(c) for c in (step.get("materials") or ())
                            if c is not None}
                ok = True
                for cid in moved:
                    if cid in mat_cids or cid in (
                            step.get("targets") or ()):
                        ok = False
                        break
                    if cid not in cost_cids and cid not in disc_cids:
                        ok = False
                        break
                    if int(ns["field"].get(cid, 0)) > int(st["field"].get(cid, 0)):
                        ok = False
                        break
                if not ok:
                    continue
        out.append(ns)
    return out


_ORIG = {}
_PATCHED = False


def install():
    global _PATCHED
    if _PATCHED:
        return
    FP.patch_formal()
    for mod, name in ((FMO, "candidate_targets"), (FMS, "candidate_targets"),
                      (FMC, "candidate_targets"), (FM, "candidate_targets")):
        _ORIG[(id(mod), name)] = getattr(mod, name)
        setattr(mod, name, hand_enumerate_targets)
    _PATCHED = True


def uninstall():
    global _PATCHED
    if not _PATCHED:
        return
    for (mid, name), fn in list(_ORIG.items()):
        for mod in (FMO, FMS, FMC, FM):
            if id(mod) == mid:
                setattr(mod, name, fn)
    _PATCHED = False
