"""Real ocgcore probes via the existing read-only DuelSession driver."""
import json
from . import paths
from . import identity as ID

_FILLER = 12580477  # 雷击 filler spell


def _bc():
    import sys
    from pathlib import Path
    root = str(Path(__file__).resolve().parents[2])
    if root not in sys.path:
        sys.path.insert(0, root)
    from experiments.circular_v2.r16 import battle_cases as BC
    from experiments.circular_v2.r12.verify_engine import Driver
    from experiments.circular_v2 import choice_filter as CF
    return BC, Driver, CF


def _spec(BC, hand, deck_targets=(), extra=(), grave=(), mzone=(), opp_hand=()):
    deck = [int(x) for x in deck_targets]
    fillers = BC.deck(20)
    while len(deck) < 20:
        deck.append(fillers[len(deck)])
    mz = [x if isinstance(x, dict) else BC.card(int(x)) for x in mzone]
    return BC.make_spec(self_player=0, hand=[int(x) for x in hand],
                        deck=deck, extra=[int(x) for x in extra],
                        grave=list(grave), mzone=mz,
                        opp_hand=list(opp_hand), opp_deck=BC.deck(20))


def probe_initial(cid, deck_targets=(), hand_extra=(), grave=(), mzone=(),
                  extra=()):
    BC, Driver, CF = _bc()
    spec = _spec(BC, [cid] + list(hand_extra), deck_targets, extra, grave,
                 mzone)
    drv = Driver(spec)
    p = drv.ev.get("prompt")
    raw, err = CF.prompt_choices(p) if p else (None, None)
    return {"card": int(cid), "name": ID.name(cid),
            "prompt": p.get("name") if p else None,
            "labels": [c.get("label") for c in (raw or [])],
            "error": err}


def drive(cid, deck_targets=(), hand_extra=(), grave=(), mzone=(),
          extra=(), max_steps=14):
    BC, Driver, CF = _bc()
    spec = _spec(BC, [cid] + list(hand_extra), deck_targets, extra, grave,
                 mzone)
    drv = Driver(spec)
    events = []
    for i in range(max_steps):
        p = drv.ev.get("prompt")
        if not p:
            break
        raw, err = CF.prompt_choices(p) if p else (None, None)
        if not raw:
            break
        labs = [c.get("label") or "" for c in raw]
        events.append({"i": i, "prompt": p.get("name"),
                       "player": p.get("player"), "labels": labs[:12]})
        pick = None
        for pref in ("activate:", "spsummon:", "summon:", "select:",
                     "place:", "position:", "no_chain"):
            for c in raw:
                if (c.get("label") or "").startswith(pref):
                    pick = c
                    break
            if pick is not None:
                break
        if pick is None:
            pick = raw[0]
        drv.session.respond(pick)
        drv.ev = drv.session.advance()
    snap = drv.session.snapshot2()
    z = snap.get("zones") or {}
    def codes(side, loc):
        return [x.get("code") for x in (z.get(side, {}).get(loc) or ())]
    return {"card": int(cid), "name": ID.name(cid), "events": events,
            "final": {"hand0": codes("0", "hand"),
                      "deck0_count": len(codes("0", "deck")),
                      "mzone0": codes("0", "mzone"),
                      "grave0": codes("0", "grave")}}


PROBES = [
    (81275020, [53932291], [], [], []),
    (36521307, [16360142], [], [], []),
    (18319762, [23950192], [], [], []),
    (18319762, [23950192], [12580477], [], []),
    (9396662, [23950192], [], [], []),
    (9396662, [23950192], [], [], [53493204]),
    (55144522, [], [], [], []),
    (32807846, [40044918], [], [], []),
    (81439173, [16360142], [], [], []),
    (83764718, [], [], [], []),
    (83764718, [], [], [16360142], []),
    (18940725, [17827173], [], [], []),
    (35552985, [2463794], [], [], []),
    (2463794, [2463794], [], [], []),
    (14558127, [], [], [], []),
    (10045474, [], [], [], []),
]


def run_engine_validation():
    rows = []
    for cid, targets, hand_extra, grave, mzone in PROBES:
        try:
            r = probe_initial(cid, targets, hand_extra, grave, mzone)
        except Exception as exc:
            r = {"card": cid, "name": ID.name(cid), "error": repr(exc)}
        r["context"] = {"deck_targets": targets, "hand_extra": hand_extra,
                        "grave": grave, "mzone": mzone}
        rows.append(r)
    seqs = []
    for cid, targets, hand_extra, grave, mzone in (
            (83764718, [], [], [16360142], []),
            (55144522, [], [], [], []),
            (9396662, [23950192], [], [], [53493204]),
            (18319762, [23950192], [12580477], [], []),
            (81275020, [53932291], [], [], [])):
        try:
            seqs.append(drive(cid, targets, hand_extra, grave, mzone))
        except Exception as exc:
            seqs.append({"card": cid, "name": ID.name(cid),
                         "error": repr(exc)})
    return {"probes": rows, "sequences": seqs,
            "note": "只读真实 ocgcore；未修改 MDPro3 安装目录。"}


def save_engine_validation(path=None):
    out = paths.OUT / "engine_validation.json"
    data = run_engine_validation()
    paths.write_json(path or out, data)
    return data


if __name__ == "__main__":
    d = save_engine_validation()
    print(json.dumps({"probes": len(d["probes"]),
                      "sequences": len(d["sequences"])}, ensure_ascii=False))
