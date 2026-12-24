"""R23.1 engine validation: R17 arena local checks + original ocgcore probes."""
import json
import time

from . import paths
from . import role_v2 as R
from . import decks as DK

PROBES = [
    ("speedroid", 81275020, [53932291], [], [], [], [], ["activate", "spsummon"]),
    ("zhanji", 36521307, [16360142], [], [], [], [], ["activate", "spsummon"]),
    ("ice_setter", 18319762, [23950192], [12580477], [], [], [], ["activate"]),
    ("ice_mirror", 9396662, [23950192], [], [], [53493204], [], ["activate", "spsummon"]),
    ("draw2", 55144522, [], [], [], [], [], ["activate"]),
    ("reinforce", 32807846, [40044918], [], [], [], [], ["activate"]),
    ("burial", 81439173, [16360142], [], [], [], [], ["activate"]),
    ("reborn", 83764718, [], [], [16360142], [], [], ["activate"]),
    ("bonfire", 85106525, [18940725], [], [], [], [], ["activate"]),
    ("coffin", 2463794, [2463794], [], [], [], [], ["activate"]),
    ("fiendsmith", 35552985, [2463794], [], [], [], [], ["activate"]),
    ("clock_trap", 2511, [], [], [], [], [], ["sset"]),
    ("robin", 18940725, [17827173], [], [], [], [], ["summon", "activate"]),
    ("nadir", 1984618, [], [], [], [], [53493204], ["activate"]),
    ("ash", 14558127, [], [], [], [], [], []),
    ("impermanence", 10045474, [], [], [], [], [], []),
]


def _run_probe(spec, use_arena=False):
    from experiments.circular_v2.r23 import engine_validation as EV
    BC, Driver, CF = EV._bc()
    label, cid, targets, hand_extra, grave, mzone, extra, expect = spec
    bc_spec = EV._spec(BC, [cid] + list(hand_extra), targets, extra, grave,
                       mzone)
    if use_arena:
        from experiments.circular_v2.r17.arena import ArenaSession
        sess = ArenaSession(bc_spec, mode="v2", extended=True)
        ev = sess.advance()
    else:
        sess = Driver(bc_spec)
        ev = sess.ev
    p = ev.get("prompt")
    raw, err = CF.prompt_choices(p) if p else (None, None)
    labels = [c.get("label") or "" for c in (raw or [])]
    if use_arena:
        sess.close()
    return {"label": label, "card": cid, "prompt": p.get("name") if p else None,
            "labels": labels[:20], "error": err, "expected_keywords": expect}


def _drive(spec, max_steps=12):
    from experiments.circular_v2.r23 import engine_validation as EV
    try:
        return EV.drive(spec[1], spec[2], spec[3], spec[4], spec[5],
                        spec[6], max_steps=max_steps)
    except Exception as exc:
        return {"card": spec[1], "error": repr(exc)}


def _verified(probe, drive):
    kw = probe.get("expected_keywords") or []
    if not kw:
        return {"verified": None, "reason": "no deterministic prompt expectation"}
    texts = list(probe.get("labels") or [])
    for ev in (drive or {}).get("events") or []:
        texts.extend(ev.get("labels") or [])
    hit = sorted({k for k in kw if any(k in t for t in texts)})
    return {"verified": bool(hit), "hits": hit,
            "divergence": None if hit else "expected label keyword absent"}


def run():
    t0 = time.perf_counter()
    probes, seqs, divergences = [], [], []
    for spec in PROBES:
        try:
            p = _run_probe(spec, use_arena=False)
        except Exception as exc:
            p = {"label": spec[0], "card": spec[1], "error": repr(exc)}
        probes.append(p)
        if spec[7]:
            d = _drive(spec)
            seqs.append({"label": spec[0], "drive": d})
            v = _verified(p, d)
            p["verification"] = v
            if v.get("verified") is False:
                divergences.append({
                    "label": spec[0], "card": spec[1],
                    "abstract_plan": spec[7],
                    "legal_labels": p.get("labels"),
                    "divergence_step": 0,
                    "missing_semantics": v.get("divergence"),
                })
    arena_rows = []
    from experiments.circular_v2.r17.arena import arena_available
    if arena_available():
        for spec in PROBES[:3]:
            try:
                arena_rows.append(_run_probe(spec, use_arena=True))
            except Exception as exc:
                arena_rows.append({"label": spec[0], "error": repr(exc)})
    model_rows = []
    for spec in PROBES:
        deck_name = "hero"
        try:
            deck = DK.load_deck(deck_name)
            a = R.analyze_card(spec[1], deck, depth=2, budget=80)
            model_rows.append({"label": spec[0], "card": spec[1],
                               "roles": a.get("roles")})
        except Exception as exc:
            model_rows.append({"label": spec[0], "card": spec[1],
                               "error": repr(exc)})
    out = {
        "schema": "r231_engine_validation_v1",
        "arena_available": bool(arena_available()),
        "arena_checks": arena_rows,
        "probes": probes,
        "sequences": seqs,
        "model_roles_reference": model_rows,
        "divergences": divergences,
        "stats": {
            "probes": len(probes),
            "sequences": len(seqs),
            "verified": sum(1 for p in probes
                            if (p.get("verification") or {}).get("verified")),
            "unverified": sum(1 for p in probes
                              if (p.get("verification") or {}).get(
                                  "verified") is False),
            "errors": sum(1 for p in probes if p.get("error")),
            "unimplemented_rules": len(divergences),
        },
        "elapsed_s": round(time.perf_counter() - t0, 3),
        "note": "原始 ocgcore 只读复放；R17 arena 用于本地对照；未修改 MDPro3。",
    }
    paths.write_json(paths.OUT / "engine_validation_r231.json", out)
    return out


if __name__ == "__main__":
    d = run()
    print(json.dumps(d["stats"], ensure_ascii=False))
