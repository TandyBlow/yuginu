"""Controlled real-ocgcore scenario runner with full parsed events."""
from experiments.circular_v2.r252 import engine_exec as EE
from experiments.circular_v2.r252 import prompt_match as PM


def _raw(d):
    raw, err = d.raw()
    return raw or [], err


def _auto_choice(name, raw):
    if name == "SELECT_IDLECMD":
        return PM.choose_pass(raw) or PM.choose_first(raw, ("to_ep", "to_bp"))
    if name == "SELECT_CHAIN":
        return PM.choose_pass(raw) or PM.choose_first(raw, ("no_chain",))
    if name == "SELECT_EFFECTYN":
        return PM.choose_first(raw, ("no:", "no")) or (raw[0] if raw else None)
    if name in ("SELECT_POSITION", "SELECT_SUM_POSITION"):
        return PM.choose_first(raw, ("position:1", "position:0x1",
                                     "position:4")) or (raw[0] if raw else None)
    if name in ("SELECT_MULTI", "SELECT_UNSELECT_CARD"):
        return PM.choose_first(raw, ("finish",)) or PM.choose_pass(raw) \
            or (raw[-1] if raw else None)
    return raw[0] if raw else None


def _pick(raw, spec):
    if spec.get("pass"):
        return PM.choose_pass(raw)
    if "exact" in spec:
        return next((c for c in raw if c["label"] == spec["exact"]), None)
    if "prefixes" in spec:
        return PM.choose_first(raw, tuple(spec["prefixes"]))
    pref = spec.get("prefix")
    if pref is not None:
        idx = int(spec.get("index", 0))
        cands = [c for c in raw if str(c["label"]).startswith(pref)]
        return cands[idx] if len(cands) > idx else None
    if "contains" in spec:
        need = spec["contains"]
        idx = int(spec.get("index", 0))
        cands = [c for c in raw if need in str(c["label"])]
        return cands[idx] if len(cands) > idx else None
    return None


def _zone_codes(entries):
    out = []
    for e in entries or ():
        out.append(int(e.get("code")) if isinstance(e, dict) else int(e))
    return out


def _zone_meta(entries):
    out = []
    for e in entries or ():
        if not isinstance(e, dict):
            continue
        out.append({"code": int(e.get("code")), "sequence": e.get("sequence"),
                    "position": e.get("position"),
                    "disabled": bool(e.get("disabled")),
                    "overlays": [int(o.get("code")) for o in
                                 (e.get("overlays") or ())]})
    return out


def snapshot_state(d):
    snap = d.session.snapshot2()
    players = {}
    for pl in ("0", "1"):
        zp = (snap.get("zones") or {}).get(pl) or {}
        players[pl] = {
            "hand": _zone_codes(zp.get("hand")),
            "mzone": _zone_meta(zp.get("mzone")),
            "szone": _zone_meta(zp.get("szone")),
            "grave": _zone_codes(zp.get("grave")),
            "banished": _zone_codes(zp.get("removed")),
            "extra": _zone_codes(zp.get("extra")),
            "extra_faceup": _zone_codes(zp.get("fzone")),
        }
    return {
        "lp": [int(x) for x in (snap.get("lp") or (8000, 8000))],
        "deck_counts": [int(x) for x in (snap.get("deck_counts") or (0, 0))],
        "zones": players,
        "turn": snap.get("turn_count"), "phase": snap.get("phase"),
        "turn_player": snap.get("turn_player"),
        "restrictions": snap.get("restrictions"),
        "chain": snap.get("chain"),
        "normal_summon_activity": snap.get("normal_summon_activity"),
        "flags": snap.get("flags"),
        "atkdef": snap.get("atkdef"),
        "dyn_effects": snap.get("dyn_effects"),
    }


def run_scenario(deck, hand, opp_hand=(), opp_mzone=(), opp_deck=None,
                 opp_szone=(), opp_extra=(), grave=(), mzone=(), szone=(),
                 script=None, max_prompts=160, seed=7, label="scenario",
                 lp=None, opp_lp=None, opp_grave=(), removed=()):
    """Replay a prompt script on real ocgcore; keep every parsed event."""
    deck_d = deck if isinstance(deck, dict) else {"main": list(deck)}
    sp = EE.make_controlled_spec(
        deck_d, list(hand), mzone=list(mzone), szone=list(szone),
        grave=list(grave), opp_hand=list(opp_hand),
        opp_mzone=[dict(e, position=e.get("position", 1))
                   for e in opp_mzone],
        opp_szone=[dict(e, position=e.get("position", 1))
                   for e in opp_szone],
        opp_deck=list(opp_deck) if opp_deck is not None else None,
        opp_extra=list(opp_extra), seed=seed)
    if lp is not None:
        sp["lp"] = int(lp)
    if opp_lp is not None:
        sp["opp_lp"] = int(opp_lp)
    if opp_grave:
        sp["opp_grave"] = list(opp_grave)
    if removed:
        sp["removed"] = list(removed)
    root = EE.root_path()
    corpus = EE.make_overlay_corpus(root=root)
    d = EE.Driver(sp, root, corpus)
    pending = [dict(s) for s in (script or [])]
    trace, ev0 = [], len(d.session.events)
    init_state = snapshot_state(d)
    try:
        for _ in range(max_prompts):
            ev = d.ev
            if ev.get("kind") != "prompt":
                break
            prompt = ev["prompt"]
            name, pl = prompt["name"], prompt.get("player")
            raw, err = _raw(d)
            labels = [c["label"] for c in raw]
            ch, note = None, None
            if pending:
                head = pending[0]
                if head.get("name") in (None, name) and \
                        head.get("player") in (None, pl):
                    ch = _pick(raw, head)
                    if ch is not None:
                        pending.pop(0)
                        note = head.get("note")
            if ch is None:
                ch = _auto_choice(name, raw)
                note = "auto"
            if ch is None:
                trace.append({"prompt": name, "player": pl,
                              "labels": labels[:40], "chosen": None})
                break
            trace.append({"prompt": name, "player": pl,
                          "chosen": ch["label"], "note": note,
                          "labels": labels[:40]})
            d.respond(ch, note or "")
        out = {
            "label": label, "ok": True, "trace": trace,
            "unused_script": pending, "initial_state": init_state,
            "state": snapshot_state(d),
            "events": [dict(e) for e in d.session.events[ev0:]],
            "core_errors": list(d.session.core.errors),
            "hand_sent": list(hand), "opp_hand_sent": list(opp_hand),
            "opp_mzone_sent": [dict(e) for e in opp_mzone],
            "opp_szone_sent": [dict(e) for e in opp_szone],
            "mzone_sent": [dict(e) for e in mzone],
            "szone_sent": [dict(e) for e in szone],
        }
    except Exception as exc:
        out = {"label": label, "ok": False,
               "error": type(exc).__name__ + ":" + str(exc),
               "trace": trace, "unused_script": pending}
    finally:
        try:
            d.close()
            corpus.close()
        except Exception:
            pass
    return out
