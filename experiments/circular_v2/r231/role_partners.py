"""Partner discovery and search-target helpers for role analysis."""
from . import contexts_v2 as CTX
from . import patches
from . import static_roles as SR


def _auto_partners(cid, deck, info):
    from experiments.circular_v2.r23 import identity as ID
    from experiments.circular_v2.r23 import matching as M
    cs = patches._semantics(cid)
    ident = ID.identity(cid)
    main = list(deck.get("main") or [])
    extra = list(deck.get("extra") or [])
    hand_p, grave_p, field_p = [], [], []
    for e in cs.get("effects") or ():
        for d in e.get("demands") or ():
            alts = [d]
            if d.get("kind") == "cost_any":
                alts = list(d.get("alternatives") or ())
            for dd in alts:
                if dd.get("kind") not in ("have_zone", "target_zone",
                                          "consume_zone"):
                    continue
                filt = dd.get("filter") or {}
                if not SR._filt_specific(filt):
                    continue
                zs = dd.get("zones") or []
                for c in sorted(set(main)) + sorted(
                        set(extra) - set(main)):
                    if c == cid:
                        continue
                    if ("mzone" in zs or "emz" in zs) and \
                            not ID.identity(c)["flags"].get("monster"):
                        continue
                    if not ID.match_filter(ID.identity(c), filt):
                        continue
                    if "grave" in zs or "removed" in zs:
                        grave_p.append(c)
                    elif "hand" in zs:
                        hand_p.append(c)
                    elif "mzone" in zs or "emz" in zs:
                        field_p.append(c)
    for e in cs.get("effects") or ():
        for s in e.get("supplies") or ():
            if s.get("kind") not in ("summon", "self_summon"):
                continue
            zs = s.get("zones") or []
            filt = s.get("filter") or {}
            if not (zs and SR._filt_specific(filt)):
                continue
            cands = []
            for c in sorted(set(main)):
                if c == cid:
                    continue
                ci = ID.identity(c)
                if ci["flags"].get("monster") and ID.match_filter(ci, filt):
                    lv = ci.get("level") or 0
                    key = (0 if 1 <= lv <= 4 and not ci["flags"].get(
                        "extra_deck") else 1, lv, c)
                    cands.append((key, c))
            cands.sort()
            if zs and any(z in ("grave", "removed") for z in zs):
                grave_p.extend(c for _, c in cands[:2])
            elif zs and "deck" in zs:
                hand_p.extend(c for _, c in cands[:1])
            elif zs and "hand" in zs:
                hand_p.extend(c for _, c in cands[:2])
    from experiments.circular_v2.r23 import demands as DM
    evs = set()
    for e in cs.get("effects") or ():
        evs |= set(e.get("trigger_events") or ())
    discarders = []
    if "TO_GRAVE" in evs or "discard" in (ident.get("desc") or ""):
        for c in sorted(set(main)):
            if c == cid:
                continue
            ccs = patches._semantics(c)
            for e in ccs.get("effects") or ():
                if not e.get("active"):
                    continue
                if not any(s.get("discard") or
                           s.get("kind") == "discard_effect"
                           for s in e.get("supplies") or ()):
                    continue
                src = {"cid": c, "uid": -800000 - c,
                       "ident": ID.identity(c), "faceup": True}
                try:
                    st_test = CTX.make_context("S1_partner", cid, deck,
                                               partner=c)
                    ok = DM.conditions_ok(st_test, e) and \
                        DM.demands_feasible(st_test, e, src)
                except Exception:
                    ok = False
                if ok:
                    discarders.append(c)
                    break
    if discarders:
        hand_p = discarders + hand_p
    field_p.sort(key=lambda c: (
        0 if ID.identity(c)["flags"].get("normal") else 1,
        ID.identity(c).get("atk") or 0, c))
    out = []
    for c in (hand_p + grave_p + field_p):
        if c not in out:
            out.append(c)
    return out[:3], (field_p[0] if field_p else None)


def _has_search_target(cid, deck, info):
    from experiments.circular_v2.r23 import matching as M
    from . import contexts_v2 as C
    st = C.make_context("S0_lone", cid, deck)
    cs = patches._semantics(cid)
    for e in cs.get("effects") or ():
        for s in e.get("supplies") or ():
            if s.get("kind") not in ("search", "to_hand"):
                continue
            zones = s.get("zones") or ["deck"]
            if not any(z in ("deck", "grave", "removed") for z in zones):
                continue
            if M.count_candidates(st, zones, s.get("owner") or "self",
                                  s.get("filter") or {}) > 0:
                return True
    return False
