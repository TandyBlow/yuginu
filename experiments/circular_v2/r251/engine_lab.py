"""Real ocgcore replay lab for R25.1 routes and counterexamples."""
from functools import lru_cache

from experiments.circular_v2.r6.card_overlay import make_overlay_corpus
from experiments.circular_v2.r6.continuation import Driver
from experiments.circular_v2.r6.continuation_util import make_controlled_spec
from experiments.circular_v2.r6.core import root_path

from . import paths as P

LAPLACE_SCRIPT = [
    "activate:c36521307", "select:c16360142", "no_chain",
    "place:0/4/0", "position:1", "no_chain",
    "activate:c27182739", "no_chain",
    "place:0/4/1", "position:1", "no_chain",
    "summon:c17946349", "place:0/4/2", "no_chain",
    "yes:c17946349", "select:c16360142", "no_chain",
    "place:0/4/3", "position:1", "no_chain",
    "spsummon:c88021907",
    "select:c36521307@p0:4:0,c27182739@p0:4:1,c17946349@p0:4:2",
    "place:0/4/0", "position:1", "no_chain", "yes:c88021907",
]


def _summary(snap):
    if not snap:
        return None
    z0 = snap["zones"]["0"]
    return {
        "turn": snap.get("turn_count"), "phase": snap.get("phase"),
        "our_field": [{"code": e["code"], "seq": e["sequence"],
                       "overlays": [o["code"] for o in e.get("overlays", ())]}
                      for e in z0["mzone"]],
        "our_szone": [e["code"] for e in z0["szone"]],
        "our_hand": [e["code"] for e in z0["hand"]],
        "our_grave": [e["code"] for e in z0["grave"]],
        "our_removed": [e["code"] for e in z0["removed"]],
    }


@lru_cache(maxsize=1)
def _root():
    return root_path()


def replay(deck, hand, script, seed=7, max_extra=12, opp_hand=None):
    """Run label matchers in order; record first mismatch and final state."""
    if opp_hand is None:
        opp_hand = [89631139] * 5
    sp = make_controlled_spec(deck, hand, opp_hand=opp_hand, seed=seed)
    root = _root()
    corpus = make_overlay_corpus(root=root)
    d = Driver(sp, root, corpus)
    trace, mismatch = [], None
    i = 0
    try:
        for want in script:
            for _ in range(max_extra):
                ev = d.ev
                if ev.get("kind") != "prompt":
                    mismatch = {"step": i, "want": want,
                                "reason": "duel_ended_before:" + ev.get("kind", "")}
                    break
                p = ev["prompt"]
                raw, err = d.raw()
                if err:
                    mismatch = {"step": i, "want": want, "prompt": p["name"],
                                "reason": "unsupported_prompt", "error": err}
                    break
                if p.get("player") != d.self_player:
                    labels0 = [c["label"] for c in raw]
                    pref = ("no_chain", "to_ep", "cancel")                         if not (p["name"] == "SELECT_IDLECMD"
                                and "to_ep" in labels0) else ("to_ep",)
                    ch = next((c for c in raw if c["label"] in pref), raw[0])
                    trace.append({"i": i, "prompt": p["name"],
                                  "player": p.get("player"),
                                  "label": ch["label"], "auto": True})
                    d.respond(ch)
                    i += 1
                    continue
                labels = [c["label"] for c in raw]
                ch = next((c for c in raw
                           if c["label"].startswith(want) or want in c["label"]),
                          None)
                if ch is None:
                    trace.append({"i": i, "prompt": p["name"],
                                  "player": p.get("player"),
                                  "labels": labels[:30]})
                    if p["name"] == "SELECT_CHAIN" and want == "no_chain":
                        continue
                    mismatch = {"step": i, "want": want, "prompt": p["name"],
                                "available": labels[:40],
                                "reason": "label_not_offered"}
                    break
                trace.append({"i": i, "prompt": p["name"], "label": ch["label"]})
                d.respond(ch)
                i += 1
                break
            if mismatch:
                break
        nxt = None
        if d.ev.get("kind") == "prompt" and not mismatch:
            p = d.ev["prompt"]
            raw, _ = d.raw()
            nxt = {"prompt": p["name"], "player": p.get("player"),
                   "labels": [c["label"] for c in (raw or [])][:30]}
        return {"ok": mismatch is None, "mismatch": mismatch,
                "trace": trace, "next": nxt,
                "final": _summary(d.session.snapshot2()),
                "events": [{"kind": e["kind"], "code": e.get("code"),
                            "controller": e.get("controller")}
                           for e in d.session.events
                           if e["kind"] in ("chain_activate", "chain_negated",
                                            "special_summon", "summon")][:40]}
    finally:
        d.close()
        corpus.close()


def zhanji_deck():
    return P.read_ydk(P.R25_OUT / "decks" / "zhanji_r25_40_15.ydk")
