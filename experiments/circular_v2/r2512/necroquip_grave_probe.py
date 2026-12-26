"""P1 grave-after-material engine probe (split module)."""
from experiments.circular_v2.r25112 import engine_probe_lib as EL
from experiments.circular_v2.r2512 import constants as K
from experiments.circular_v2.r2512 import paths as P
from experiments.circular_v2.r2512 import runtime as RT
from experiments.circular_v2.r2512.probe_common import (
    STARTER, _loop, _pass, _pick, _snap, _starter_deck)


def probe_grave_after_material():
    """Starter with GY benefit: link Solkius -> revive from GY -> Necroquip."""
    deck = _starter_deck(eng=1)
    hand = RT.hand_with([], "A")
    d, corpus = EL.make_driver(deck, hand, opp_hand=[EL.CHAI] * 5,
                               mzone=[72328962])
    state = {"did": [], "picked": set(), "labels": []}
    steps = ["link", "soul", "e1", "e2", "necro", "e3", "xyz"]
    try:
        def chooser(p, raw, is_self):
            name = p["name"]
            labs = EL.labels(raw)
            if not is_self:
                return _pass(raw), "opp_pass", False
            if name == "SELECT_IDLECMD":
                for key in steps:
                    if key in state["did"]:
                        continue
                    prev = steps[steps.index(key) - 1] if key != "link" else None
                    if prev and prev not in state["did"]:
                        break
                    needle = {
                        "link": "spsummon:c%d" % K.REQUIEM,
                        "soul": "activate:c72328962",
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
            if name == "SELECT_CARD":
                if "xyz" in state["did"] and "xyz_pick" not in state["did"]:
                    ch = next((c for c in raw if
                               ("c%d" % K.NECROQUIP) in str(c.get("label")) and
                               ("c%d" % K.COMPONENTS[0]) in str(c.get("label"))),
                              None)
                    if ch is not None:
                        state["did"].append("xyz_pick")
                        return ch, "pick_xyz_mats", False
                if "soul" in state["did"] and "soul_pick" not in state["did"]:
                    ch = next((c for c in raw if
                               str(c.get("label", "")).startswith("select:")),
                              None)
                    if ch is not None:
                        state["did"].append("soul_pick")
                        return ch, "pick_soul_cost", False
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
                    ch = _pick(raw, "c%d" % K.REQUIEM)
                    if ch is not None:
                        state["did"].append("e3_pick")
                        return ch, "pick_revive_cost", False
                return raw[0], "select_first", False
            if name == "SELECT_UNSELECT_CARD":
                need = []
                if "link" in state["did"] and "link_mat" not in state["did"]:
                    need = [72328962]
                if "necro" in state["did"] and "necro_mat" not in state["did"]:
                    need = [K.COMPONENTS[0], K.REQUIEM]
                for cid in need:
                    lab = "c%d" % cid
                    if lab in state["picked"]:
                        continue
                    ch = _pick(raw, lab, prefixes=("unselect_pick",))
                    if ch is not None:
                        state["picked"].add(lab)
                        if cid == 72328962:
                            state["did"].append("link_mat")
                        if cid == K.REQUIEM:
                            state["did"].append("necro_mat")
                        return ch, "pick_" + lab, False
                return _pick(raw, "finish") or raw[0], "unselect_done", False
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
                "did": state["did"], "core_errors": list(d.session.core.errors)}
    except Exception as exc:
        return {"ok": False, "error": type(exc).__name__ + ":" + str(exc)}
    finally:
        EL.close(d, corpus)


