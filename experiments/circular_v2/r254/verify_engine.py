"""Controlled real-ocgcore scenario runner for R25.4 counterfactuals."""
from collections import Counter

from experiments.circular_v2.r252 import engine_exec as EE
from experiments.circular_v2.r252 import prompt_match as PM
from . import paths as P

DEFAULT_FILLER = 89631139
PASS_PROMPTS = ("SELECT_CHAIN", "SELECT_IDLECMD")


def _raw(d):
    raw, err = d.raw()
    return raw or [], err


def _auto_choice(prompt, raw):
    name = prompt["name"]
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


def _events(d):
    evs = getattr(d.session, "events", None)
    if evs is None:
        return []
    return list(evs)


def _event_brief(events):
    out = []
    for e in events:
        if not isinstance(e, dict):
            continue
        k = e.get("kind")
        if k in ("chain_activate", "chain_solved", "draw", "sp_summon",
                 "summon", "move", "damage", "destroy"):
            out.append({x: e.get(x) for x in
                        ("kind", "code", "controller", "player", "desc_code",
                         "reason", "position", "count", "codes") if x in e})
    return out


def _zones(d):
    snap = d.session.snapshot2()
    z = snap.get("zones") or {}
    out = {}
    for pl in ("0", "1"):
        zp = z.get(pl) or {}
        out[pl] = {k: [int(e.get("code")) if isinstance(e, dict) else int(e)
                       for e in (zp.get(k) or ())]
                   for k in ("hand", "mzone", "szone", "grave", "extra",
                             "removed")}
    return out


def run(deck, hand, opp_hand=(), opp_mzone=(), opp_deck=None, opp_szone=(),
        opp_extra=(), grave=(), mzone=(), szone=(), script=None,
        max_prompts=160, seed=7, label="scenario"):
    deck_d = P.read_ydk(deck) if not isinstance(deck, dict) else deck
    sp = EE.make_controlled_spec(
        deck_d, list(hand), mzone=list(mzone), szone=list(szone),
        grave=list(grave),
        opp_hand=list(opp_hand),
        opp_mzone=[dict(e, position=e.get("position", 1))
                   for e in opp_mzone],
        opp_szone=[dict(e, position=e.get("position", 1))
                   for e in opp_szone],
        opp_deck=list(opp_deck) if opp_deck is not None else None,
        opp_extra=list(opp_extra), seed=seed)
    root = EE.root_path()
    corpus = EE.make_overlay_corpus(root=root)
    d = EE.Driver(sp, root, corpus)
    pending = [dict(s) for s in (script or [])]
    trace, ev0 = [], len(_events(d))
    try:
        for _ in range(max_prompts):
            ev = d.ev
            if ev.get("kind") != "prompt":
                break
            prompt = ev["prompt"]
            name = prompt["name"]
            pl = prompt.get("player")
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
                ch = _auto_choice(prompt, raw)
                note = "auto"
            if ch is None:
                trace.append({"prompt": name, "player": pl,
                              "labels": labels[:30], "chosen": None})
                break
            trace.append({"prompt": name, "player": pl, "chosen": ch["label"],
                          "note": note, "labels": labels[:30]})
            d.respond(ch, note or "")
        result = {
            "label": label, "ok": True, "trace": trace,
            "unused_script": pending,
            "zones": _zones(d),
            "events": _event_brief(_events(d)[ev0:]),
            "hand_sent": list(hand),
            "opp_hand_sent": list(opp_hand),
            "opp_mzone_sent": [dict(e) for e in opp_mzone],
        }
    except Exception as exc:
        result = {"label": label, "ok": False,
                  "error": type(exc).__name__ + ":" + str(exc),
                  "trace": trace, "unused_script": pending}
    finally:
        try:
            d.close()
            corpus.close()
        except Exception:
            pass
    return result


def summarize_prompt_names(result):
    return [(t.get("prompt"), t.get("player"), t.get("chosen"))
            for t in result.get("trace") or ()]


def hand_actions(result):
    return [t.get("chosen") for t in result.get("trace") or ()
            if t.get("prompt") == "SELECT_IDLECMD"]


def chain_offers(result):
    return [t.get("chosen") for t in result.get("trace") or ()
            if t.get("prompt") == "SELECT_CHAIN"]


def has_enabled(result, cid):
    pref = "activate:c%d" % int(cid)
    return any(str(c).startswith(pref) for c in hand_actions(result))
