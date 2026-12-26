"""Shared prompt-drain helpers for Rextremende engine probes."""
from experiments.circular_v2.r25112 import engine_probe_lib as EL


def start_action(d, cid):
    raw, _ = d.raw()
    ch = EL.find(raw, "c%d" % cid, ("activate",))
    if ch is None:
        return None, EL.labels(raw)[:14]
    d.respond(ch, "activate_%d" % cid)
    return ch, None


def drain(d, state, choose_veiler=False, on_chain=None, on_card=None,
          accept_trigger=None):
    for _ in range(60):
        if d.ev.get("kind") != "prompt":
            break
        p = d.ev["prompt"]
        raw, _ = d.raw()
        labs = EL.labels(raw)
        name = p["name"]
        is_self = p.get("player") == d.self_player
        if name == "SELECT_IDLECMD":
            break
        if name in ("SELECT_CHAIN", "SELECT_EFFECTYN"):
            if on_chain:
                on_chain(p, raw, labs, is_self)
            hit = next((c for c in raw if "c%d" % EL.VEILER in c["label"]),
                       None)
            if hit is not None:
                state["veiler_offered"] = True
                if choose_veiler and not state.get("veiler_used"):
                    state["veiler_used"] = True
                    d.respond(hit, "veiler")
                    state["trace"].append({"prompt": name,
                                           "choice": hit["label"]})
                    continue
            if accept_trigger is not None:
                if name == "SELECT_EFFECTYN":
                    hit = next((c for c in raw
                                if str(c.get("label", "")).startswith("yes")
                                and ("c%d" % accept_trigger) in c["label"]),
                               None)
                else:
                    hit = next((c for c in raw
                                if str(c.get("label", "")).startswith("chain")
                                and ("c%d" % accept_trigger) in c["label"]),
                               None)
                if hit is not None:
                    state["rex_trigger_used"] = True
                    d.respond(hit, "accept_rex_trigger")
                    state["trace"].append({"prompt": name,
                                           "choice": hit["label"]})
                    continue
            ch = EL.pass_choice(raw)
        elif name == "SELECT_CARD":
            if on_card:
                got = on_card(p, raw, labs, state)
                if got is not None:
                    d.respond(got, "card")
                    state["trace"].append({"prompt": name,
                                           "labels": labs[:10],
                                           "choice": got["label"]})
                    continue
            ch = raw[0]
        elif name == "SELECT_OPTION":
            ch = raw[-1]
        elif name == "SELECT_POSITION":
            ch = next((c for c in raw if c["label"] == "position:1"), raw[0])
        else:
            ch = raw[0]
        if ch is None:
            break
        d.respond(ch, "step")
        state["trace"].append({"prompt": name, "choice": ch["label"]})
    return state
