"""P1 real-engine Necroquip probes (manual route, negative, hand cost)."""
from experiments.circular_v2.r25112 import engine_probe_lib as EL
from experiments.circular_v2.r2512 import constants as K
from experiments.circular_v2.r2512 import paths as P
from experiments.circular_v2.r2512 import runtime as RT
from experiments.circular_v2.r2512.probe_common import (
    STARTER, _loop, _pass, _pick, _snap, _starter_deck)


def probe_manual(shuffle_requiem=False, stop_after=None):
    """Field LIGHT Fiend -> Requiem -> Engraver -> equip -> Necroquip -> Caesar."""
    deck = _starter_deck(eng=1)
    hand = RT.hand_with([], "A")
    d, corpus = EL.make_driver(deck, hand, mzone=[STARTER])
    state = {"did": [], "neg_offer": None, "picked": set()}
    steps = ["link", "e1", "e2", "necro", "e3", "xyz"]
    try:
        def chooser(p, raw, is_self):
            name = p["name"]
            labs = EL.labels(raw)
            if not is_self:
                return _pass(raw), "opp_pass", False
            if name == "SELECT_IDLECMD":
                if stop_after and stop_after in state["did"]:
                    state["neg_offer"] = {
                        "necro_offered": any(
                            l.startswith("spsummon:c%d" % K.NECROQUIP)
                            for l in labs),
                        "labels": labs}
                    return _pass(raw), "stop_" + stop_after, True
                for key in steps:
                    if key in state["did"]:
                        continue
                    prev = steps[steps.index(key) - 1] if key != "link" else None
                    if prev and prev not in state["did"]:
                        break
                    needle = {
                        "link": "spsummon:c%d" % K.REQUIEM,
                        "e1": "activate:c%d" % K.REQUIEM,
                        "e2": "activate:c%d" % K.REQUIEM,
                        "necro": "spsummon:c%d" % K.NECROQUIP,
                        "e3": "activate:c%d" % K.COMPONENTS[0],
                        "xyz": "spsummon:c%d" % K.CAESAR}[key]
                    ch = _pick(raw, needle)
                    if ch is not None:
                        state["did"].append(key)
                        return ch, "do_" + key, False
                    break
                return _pass(raw), "idle_stop", True
            if name == "SELECT_UNSELECT_CARD":
                need = []
                if "link" in state["did"] and "link_mat" not in state["did"]:
                    need = [STARTER]
                if "necro" in state["did"] and "necro_mat" not in state["did"]:
                    need = [K.COMPONENTS[0], K.REQUIEM]
                for cid in need:
                    lab = "c%d" % cid
                    if lab in state["picked"]:
                        continue
                    ch = _pick(raw, lab, prefixes=("unselect_pick",))
                    if ch is not None:
                        state["picked"].add(lab)
                        if len(state["picked"]) == 1 and "link" in state["did"]:
                            state["did"].append("link_mat")
                        if lab == "c%d" % K.REQUIEM:
                            state["did"].append("necro_mat")
                        return ch, "pick_" + lab, False
                return _pick(raw, "finish") or raw[0], "unselect_done", False
            if name == "SELECT_CARD":
                if "e1" in state["did"] and "e1_pick" not in state["did"]:
                    ch = _pick(raw, "c%d" % K.COMPONENTS[0])
                    if ch is not None:
                        state["did"].append("e1_pick")
                        return ch, "pick_engraver_deck", False
                if "e2" in state["did"] and "e2_pick" not in state["did"]:
                    ch = _pick(raw, "c%d" % K.COMPONENTS[0])
                    if ch is not None:
                        state["did"].append("e2_pick")
                        return ch, "pick_engraver_equip", False
                if "e3" in state["did"] and "e3_pick" not in state["did"]:
                    want = (K.REQUIEM if shuffle_requiem else STARTER)
                    ch = _pick(raw, "c%d" % want)
                    if ch is not None:
                        state["did"].append("e3_pick")
                        return ch, "pick_revive_cost", False
                return raw[0], "select_first", False
            if name == "SELECT_CHAIN":
                return _pass(raw), "pass_chain", False
            if name == "SELECT_EFFECTYN":
                return (_pick(raw, "yes", prefixes=("yes",)) or raw[0],
                        "effectyn", False)
            if name in ("SELECT_PLACE", "SELECT_POSITION", "SELECT_OPTION"):
                return raw[0], name.lower(), False
            return raw[0], "other", False

        trace = _loop(d, chooser)
        return {"ok": True, "trace": trace, "final": _snap(d),
                "neg_offer": state.get("neg_offer"), "did": state["did"],
                "core_errors": list(d.session.core.errors)}
    except Exception as exc:
        return {"ok": False, "error": type(exc).__name__ + ":" + str(exc)}
    finally:
        EL.close(d, corpus)


def probe_hand_cost_trigger(option_idx=0):
    """Necroquip (2): monster hand->GY as activation cost offers equip/draw."""
    deck = _starter_deck(eng=1)
    if K.COMPONENTS[1] not in deck["main"]:
        deck["main"][-1] = K.COMPONENTS[1]
    deck["fillers"] = sorted(set(deck["main"]) - {STARTER, K.COMPONENTS[0]})
    hand = RT.hand_with([K.COMPONENTS[0]], "A")
    d, corpus = EL.make_driver(deck, hand, opp_hand=[EL.CHAI] * 5,
                               mzone=[K.NECROQUIP])
    ctx = {"activated": False, "offers": [], "responded": False,
           "option": None}
    try:
        def chooser(p, raw, is_self):
            name = p["name"]
            labs = EL.labels(raw)
            if not is_self:
                if name in ("SELECT_CHAIN", "SELECT_EFFECTYN") and \
                        any("c%d" % K.NECROQUIP in l for l in labs):
                    ctx["offers"].append({"prompt": name, "labels": labs,
                                          "actor": "opp"})
                return _pass(raw), "opp_pass", False
            if name == "SELECT_IDLECMD":
                if not ctx["activated"]:
                    ch = _pick(raw, "activate:c%d" % K.COMPONENTS[0],
                               prefixes=("activate",))
                    if ch is not None:
                        ctx["activated"] = True
                        return ch, "engraver_e1", False
                return _pass(raw), "stop", True
            if name in ("SELECT_CHAIN", "SELECT_EFFECTYN"):
                if any("c%d" % K.NECROQUIP in l for l in labs) and \
                        not ctx["responded"]:
                    ctx["offers"].append(
                        {"prompt": name, "labels": labs, "actor": "self"})
                    ch = _pick(raw, "c%d" % K.NECROQUIP,
                               prefixes=("chain", "activate", "yes"))
                    if ch is not None:
                        ctx["responded"] = True
                        return ch, "necro_trigger", False
                return _pass(raw), "pass_chain", False
            if name == "SELECT_CARD":
                return (_pick(raw, "c%d" % K.COMPONENTS[1]) or raw[0],
                        "pick_tract", False)
            if name == "SELECT_OPTION":
                ctx["offers"].append({"prompt": name, "labels": labs,
                                      "actor": "self"})
                ch = raw[min(option_idx, len(raw) - 1)]
                ctx["option"] = ch.get("label")
                return ch, "option_%d" % option_idx, False
            return raw[0], name.lower(), False

        trace = _loop(d, chooser)
        return {"ok": True, "trace": trace, "offers": ctx["offers"],
                "trigger_offered": ctx["responded"],
                "option": ctx["option"],
                "final": _snap(d),
                "core_errors": list(d.session.core.errors)}
    except Exception as exc:
        return {"ok": False, "error": type(exc).__name__ + ":" + str(exc)}
    finally:
        EL.close(d, corpus)


def run():
    from experiments.circular_v2.r2512.necroquip_grave_probe import (
        probe_grave_after_material)
    P.utf8_stdio()
    P.ensure()
    doc = {"manual_main": probe_manual(False),
           "manual_shuffle_requiem": probe_manual(True),
           "negative_no_equip": probe_manual(False, stop_after="e1"),
           "hand_cost_trigger_equip": probe_hand_cost_trigger(0),
           "hand_cost_trigger_draw": probe_hand_cost_trigger(1),
           "grave_after_material": probe_grave_after_material()}
    P.write_json("necroquip_probes.json", doc)
    return doc


if __name__ == "__main__":
    run()
