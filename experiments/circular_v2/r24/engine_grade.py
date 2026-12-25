"""V0-V5 grading from recorded engine step traces."""
from experiments.circular_v2.r23 import identity as ID


def _codes(sn, side, loc):
    return [x.get("code") for x in
            ((sn.get("zones") or {}).get(side, {}).get(loc) or ())]


def _snaps(run, ci):
    out = [s["after"] for s in (run.get("steps") or ())[ci:]
           if s.get("after") is not None]
    if run.get("final"):
        out.append(run["final"])
    return out


def _check_zones(probe, run, ci):
    if ci is None:
        return {"ok": False, "items": ["no_chosen_step"]}
    me = str(int(probe.get("self_player", 0)))
    snaps = _snaps(run, ci)
    ok, items = True, []
    for it in probe.get("expect_zone") or ():
        seen = [it["code"] in _codes(sn, it["side"], it["loc"])
                for sn in snaps]
        good = any(seen) if it["present"] else not any(seen)
        ok = ok and good
        items.append({"side": it["side"], "loc": it["loc"],
                      "code": it["code"], "present": it["present"],
                      "ok": good})
    growth = probe.get("expect_hand_growth")
    if growth:
        base = len(_codes(run["steps"][ci].get("before") or {}, me, "hand"))
        good = any(len(_codes(sn, me, "hand")) >= base + int(growth)
                   for sn in snaps)
        ok = ok and good
        items.append({"hand_growth": int(growth), "ok": good})
    for it in probe.get("expect_disabled") or ():
        good = False
        for sn in snaps:
            for x in (((sn.get("zones") or {}).get(it["side"]) or {})
                      .get("mzone") or ()):
                if x.get("code") == it["code"] and x.get("disabled"):
                    good = True
        ok = ok and good
        items.append({"disabled": it["code"], "ok": good})
    return {"ok": ok, "items": items}


def _chain_span(steps, ci, card, kind):
    """Events from ci through the chain_end of card's first chain link."""
    if ci is None:
        return []
    evs = []
    found = kind not in ("activate", "negate", "summon_chain")
    for s in steps[ci: ci + 14]:
        evs.extend(s.get("events") or ())
        if not found:
            if any(e.get("kind") == "chain_activate"
                   and e.get("code") == card
                   for e in s.get("events") or ()):
                found = True
            continue
        if any(e.get("kind") == "chain_end" for e in s.get("events") or ()):
            break
    return evs


def grade(probe, run):
    card = int(probe["card"])
    exp = probe.get("expect_label") or ""
    kind = probe.get("kind", "activate")
    steps = run.get("steps") or ()
    matched = [i for i, s in enumerate(steps)
               if any(exp in l for l in (s.get("labels") or ()))]
    v1 = bool(matched)
    chosen = [i for i, s in enumerate(steps)
              if exp in (s.get("chosen") or "")]
    ci = chosen[0] if chosen else None
    kinds = [(e.get("kind"), e.get("code"))
             for e in _chain_span(steps, ci, card, kind)]
    if kind in ("activate", "negate"):
        v2 = any(k == "chain_activate" and c == card for k, c in kinds)
        req = probe.get("require_event") or ["chain_solved"]
        v3 = v2 and any(k in req for k, c in kinds)
    elif kind == "summon_chain":
        v2 = any(k in ("spsummoned", "summoned") for k, c in kinds)
        v3 = (any(k == "chain_activate" and c == card for k, c in kinds)
              and any(k in ("chain_solved", "chain_disabled")
                      for k, c in kinds))
    else:
        chosen_ok = ci is not None and exp in (steps[ci].get("chosen") or "")
        v2 = chosen_ok and any(k in ("spsummoned", "summoned")
                               for k, c in kinds)
        v3 = (any(k == "chain_activate" and c == card for k, c in kinds)
              and any(k in ("chain_solved", "chain_disabled")
                      for k, c in kinds))
    zc = _check_zones(probe, run, ci)
    v4 = bool(zc["ok"])
    later = steps[ci + 1:] if ci is not None else []
    chosen_later = [s.get("chosen") or "" for s in later]
    offered_later = [l for s in later for l in (s.get("labels") or ())]
    pats = probe.get("v5_patterns") or []
    v5_hits = [p for p in pats
               if any(p in c for c in chosen_later)]
    v5_offered = [p for p in pats
                  if any(p in l for l in offered_later)]
    v5 = bool(v5_hits) if pats else None
    lv = 0
    if probe.get("v0_plan"):
        lv = 0
        if v1:
            lv = 1
        if v1 and v2:
            lv = 2
        if lv == 2 and v3:
            lv = 3
        if lv == 3 and v4:
            lv = 4
        if lv == 4 and v5:
            lv = 5
    levels = {"V0": bool(probe.get("v0_plan")), "V0_plan": probe.get("v0_plan"),
              "V1": v1, "V2": v2, "V3": v3, "V4": v4,
              "V5": v5, "level": "V%d" % lv,
              "v5_hits": v5_hits, "v5_offered": v5_offered}
    target = probe.get("target_level")
    divergence = None
    if target is not None and lv < int(target):
        divergence = "reached V%d below target V%d" % (lv, int(target))
    return {"label": probe["label"], "card": card,
            "name": ID.name(card), "kind": kind,
            "expect_label": exp, "levels": levels,
            "target_level": target, "divergence": divergence,
            "v5_note": probe.get("v5_note"),
            "zone_checks": zc,
            "chosen_step": ci, "steps": len(steps),
            "v1_matched_steps": matched[:6],
            "event_kinds": sorted({k for k, c in kinds}),
            "run_error": run.get("error")}
