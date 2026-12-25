"""Real-engine probe driver with per-step snapshots and events (read-only)."""
GENERIC = ["activate:", "spsummon:", "summon:", "select:", "place:",
           "position:", "yes:", "no_chain"]


def _bc():
    from experiments.circular_v2.r23 import engine_validation as EV
    return EV._bc()


def _cards(lst, default_pos=1):
    out = []
    for i, x in enumerate(lst or ()):
        if isinstance(x, dict):
            d = dict(x)
            d.setdefault("position", default_pos)
            d.setdefault("sequence", i)
            out.append(d)
        else:
            out.append({"code": int(x), "position": default_pos,
                        "sequence": i})
    return out


def _fill(codes, n=20, start=0):
    BC = _bc()[0]
    d = [int(x) for x in (codes or ())]
    fillers = BC.deck(n, start)
    while len(d) < n:
        d.append(fillers[len(d) % len(fillers)])
    return d[:max(n, len(d))]


def build_spec(probe):
    BC, _, _ = _bc()
    s = probe.get("setup") or {}
    return BC.make_spec(
        self_player=int(probe.get("self_player", 0)),
        hand=[int(x) for x in s.get("hand") or ()],
        deck=_fill(s.get("deck"), 20, 0),
        extra=[int(x) for x in s.get("extra") or ()],
        grave=[int(x) for x in s.get("grave") or ()],
        mzone=_cards(s.get("mzone"), 1),
        szone=_cards(s.get("szone"), 0x0A),
        opp_hand=[int(x) for x in s.get("opp_hand") or ()],
        opp_deck=_fill(s.get("opp_deck"), 20, 7),
        opp_extra=[int(x) for x in s.get("opp_extra") or ()],
        opp_mzone=_cards(s.get("opp_mzone"), 1),
        opp_szone=_cards(s.get("opp_szone"), 0x0A),
    )


def snap(session):
    try:
        sn = session.snapshot2()
    except Exception as exc:
        return {"error": repr(exc)}
    z = sn.get("zones") or {}
    out = {"turn_player": sn.get("turn_player"), "phase": sn.get("phase"),
           "lp": sn.get("lp"), "deck_counts": sn.get("deck_counts"),
           "zones": {},
           "chain": [c.get("code") for c in sn.get("chain") or ()]}
    for side in ("0", "1"):
        out["zones"][side] = {}
        for loc, items in (z.get(side) or {}).items():
            out["zones"][side][loc] = [
                {"code": x.get("code"), "disabled": bool(x.get("disabled"))}
                for x in items]
    return out


def _pick(probe, labels, raw):
    by = {i: c for i, c in enumerate(raw)}
    for pref in list(probe.get("prefer") or ()) + GENERIC:
        for i, lab in enumerate(labels):
            if lab == pref or lab.startswith(pref):
                return by[i]
    return None


def run_steps(probe, max_steps=30):
    BC, Driver, CF = _bc()
    drv = Driver(build_spec(probe))
    steps, n_ev = [], 0
    try:
        for i in range(max_steps):
            p = drv.ev.get("prompt")
            if not p:
                break
            raw, err = CF.prompt_choices(p) if p else (None, None)
            if not raw:
                steps.append({"i": i, "prompt": p.get("name"),
                              "labels": [], "error": err})
                break
            labels = [c.get("label") or "" for c in raw]
            before = snap(drv.session)
            pick = _pick(probe, labels, raw)
            if pick is None:
                pick = raw[0]
            drv.session.respond(pick)
            drv.ev = drv.session.advance()
            after = snap(drv.session)
            evs = drv.session.events[n_ev:]
            n_ev = len(drv.session.events)
            steps.append({"i": i, "prompt": p.get("name"),
                          "player": p.get("player"), "labels": labels,
                          "chosen": pick.get("label"), "before": before,
                          "after": after,
                          "events": [{"kind": e.get("kind"),
                                      "code": e.get("code")} for e in evs]})
    except Exception as exc:
        return {"error": repr(exc), "steps": steps,
                "final": snap(drv.session)}
    finally:
        try:
            drv.close()
        except Exception:
            pass
    return {"steps": steps, "final": snap(drv.session)}
