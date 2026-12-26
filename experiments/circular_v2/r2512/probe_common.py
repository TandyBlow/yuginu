"""P1 real-engine stepwise probes for Necroquip Princess (93860227)."""
from experiments.circular_v2.r25112 import engine_probe_lib as EL
from experiments.circular_v2.r2512 import constants as K
from experiments.circular_v2.r2512 import paths as P
from experiments.circular_v2.r2512 import runtime as RT

STARTER = 5230799  # Magical Musket monster, LIGHT Fiend Lv3


def _pick(raw, *needles, prefixes=("",)):
    for pref in prefixes:
        for c in raw or ():
            lab = str(c.get("label", ""))
            if lab.startswith(pref) and any(n in lab for n in needles):
                return c
    return None


def _pass(raw):
    return EL.pass_choice(raw)


def _snap(d):
    snap = d.session.snapshot2()
    z = snap["zones"]["0"]
    return {
        "hand": [x.get("code") for x in z.get("hand") or []],
        "mzone": [{"code": x.get("code"),
                   "overlays": [o.get("code") for o in
                                x.get("overlays") or []]}
                  for x in z.get("mzone") or []],
        "szone": [x.get("code") for x in z.get("szone") or []],
        "grave": [x.get("code") for x in z.get("grave") or []],
        "removed": [x.get("code") for x in z.get("removed") or []],
        "extra": [x.get("code") for x in z.get("extra") or []],
    }


def _loop(d, chooser, max_steps=180):
    trace = []
    for i in range(max_steps):
        if d.ev.get("kind") != "prompt":
            trace.append({"i": i, "stopped": d.ev.get("kind")})
            break
        p = d.ev["prompt"]
        raw, err = d.raw()
        if err or not raw:
            trace.append({"i": i, "prompt": p.get("name"), "error": err})
            break
        is_self = p.get("player") == d.self_player
        ch, note, stop = chooser(p, raw, is_self)
        trace.append({"i": i, "prompt": p.get("name"), "self": is_self,
                      "labels": [str(c.get("label")) for c in raw][:16],
                      "choice": ch.get("label") if ch else None,
                      "note": note})
        if stop:
            break
        if ch is None:
            ch = raw[0]
        d.respond(ch, note or "")
    return trace


def _starter_deck(eng=1, tract=0, starter=STARTER, extra=None):
    counts = {starter: 3, K.COMPONENTS[0]: eng}
    if tract:
        counts[K.COMPONENTS[1]] = tract
    extra = list(K.EXTRA_FS_NEC if extra is None else extra)
    return RT.build_legal_deck(counts, extra)


